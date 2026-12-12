"""Live Execution Agent for real trading with Binance."""

import asyncio
import time
from decimal import Decimal
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone

from app.agents.base import BaseAgent, AgentCapability
from app.models import (
    Signal, Order, Position, Trade, VirtualAccount, Instrument, OHLCVData,
    OrderSide, OrderType, OrderStatus, PositionSide, SignalType,
    AccountStatus, Timeframe,
)
from app.core.database import get_db_session
from sqlalchemy import select, and_
from app.services.binance_live_execution import BinanceLiveExecutionAdapter, create_binance_adapter
from app.core.config import get_settings


class LiveExecutionAgent(BaseAgent):
    """AGENT 08-LIVE - Live Trade Execution: Executes real orders on Binance."""

    agent_id = "AGENT_08_LIVE"
    name = "Live Trade Execution (Binance)"
    description = "Receives approved signals and executes REAL orders on Binance Spot"
    agent_type = "live_execution"
    role = "Live order execution and position management"
    priority = 7
    capabilities = [
        AgentCapability.ORDER_EXECUTION,
        AgentCapability.PORTFOLIO_MANAGEMENT,
    ]
    default_config = {
        "enabled": False,  # Disabled by default - must be explicitly enabled
        "testnet": True,  # Start with testnet
        "symbols": ["BTCUSDT", "ETHUSDT", "BNBUSDT"],  # Default symbols
        "default_order_type": "market",
        "max_position_size_pct": 10.0,  # Max % of account per position
        "max_open_orders": 10,
        "auto_cancel_on_reject": True,
    }
    run_interval_seconds = 5  # Faster for live trading

    def __init__(self, config: Optional[Dict[str, Any]] = None, db_agent: Optional[Any] = None):
        super().__init__(config, db_agent)
        self.adapter: Optional[BinanceLiveExecutionAdapter] = None
        self._initialized = False
        self._settings = get_settings()

    async def start(self):
        """Start the live execution agent."""
        if self._running:
            return

        # Get credentials from settings (env vars)
        api_key = self._settings.binance_live_api_key
        api_secret = self._settings.binance_live_api_secret
        testnet = self._settings.binance_live_testnet
        symbols_str = self._settings.binance_live_symbols

        if not api_key or not api_secret:
            await self._log_error("Binance Live API credentials not configured in environment")
            return

        # Parse symbols
        symbols = [s.strip() for s in symbols_str.split(",") if s.strip()]

        # Initialize Binance adapter
        try:
            self.adapter = await create_binance_adapter(
                api_key=api_key,
                api_secret=api_secret,
                testnet=testnet
            )
            self._initialized = True
            await self._log_info("Binance live adapter initialized", testnet=testnet, symbols=symbols)
        except Exception as e:
            await self._log_error(f"Failed to initialize Binance adapter: {e}")
            return

        await super().start()

    async def stop(self):
        """Stop the live execution agent."""
        if self.adapter:
            try:
                await self.adapter.__aexit__(None, None, None)
            except Exception as e:
                await self._log_error(f"Error closing Binance adapter: {e}")
            self.adapter = None
            self._initialized = False
        await super().stop()

    async def _execute_cycle(self):
        """Main execution cycle for live trading."""
        if not self._initialized or not self.adapter:
            return

        try:
            # Process validated signals
            await self._process_validated_signals()

            # Manage open orders
            await self._manage_open_orders()

            # Update positions from Binance
            await self._sync_positions()

            # Check stop loss / take profit
            await self._check_stop_loss_take_profit()

            # Update account info
            await self._update_account_info()

        except Exception as e:
            await self._log_error(f"Error in live execution cycle: {e}")

    async def _process_validated_signals(self):
        """Convert validated signals to real Binance orders."""
        if not self.adapter:
            return

        async with get_db_session() as session:
            # Get validated but unexecuted signals
            result = await session.execute(
                select(Signal).where(
                    and_(
                        Signal.is_validated == True,
                        Signal.risk_check_passed == True,
                        Signal.is_executed == False,
                    )
                ).order_by(Signal.created_at)
            )
            signals = result.scalars().all()

            for signal in signals:
                await self._execute_signal(signal, session)

    async def _execute_signal(self, signal: Signal, session):
        """Execute a signal as a real Binance order."""
        if not self.adapter:
            return

        # Get account
        result = await session.execute(
            select(VirtualAccount).where(
                and_(
                    VirtualAccount.status == AccountStatus.ACTIVE,
                )
            ).limit(1)
        )
        account = result.scalar_one_or_none()
        if not account:
            await self._log_warning("No active virtual account found")
            return

        # Check max open orders
        open_orders = await self.adapter.execution.get_open_orders()
        if len(open_orders) >= self.config.get("max_open_orders", 10):
            await self._log_warning("Max open orders reached, skipping signal")
            return

        # Determine order parameters
        side = "buy" if signal.signal_type in [SignalType.ENTRY_LONG, SignalType.ADD_LONG] else "sell"
        order_type = self.config.get("default_order_type", "market")
        quantity = signal.suggested_quantity

        # Calculate position size based on risk
        if signal.suggested_risk_pct and signal.stop_loss:
            risk_amount = float(account.current_balance) * signal.suggested_risk_pct / 100
            price_diff = abs(float(signal.price) - float(signal.stop_loss))
            if price_diff > 0:
                quantity = Decimal(str(risk_amount / price_diff))
                # Check max position size
                max_pos_value = float(account.current_balance) * self.config.get("max_position_size_pct", 10.0) / 100
                current_price = float(signal.price)
                max_qty = Decimal(str(max_pos_value / current_price))
                if quantity > max_qty:
                    quantity = max_qty
        elif quantity is None:
            quantity = Decimal("1.0")  # Default fallback

        # Validate minimum quantity
        if quantity <= 0:
            await self._log_warning(f"Invalid quantity for {signal.symbol}: {quantity}")
            return

        try:
            # Place order on Binance
            if order_type == "market":
                result = await self.adapter.place_market_order(
                    symbol=signal.symbol,
                    side=side,
                    quantity=quantity
                )
            elif order_type == "limit":
                result = await self.adapter.place_limit_order(
                    symbol=signal.symbol,
                    side=side,
                    quantity=quantity,
                    price=float(signal.price),
                )
            else:
                await self._log_warning(f"Unsupported order type: {order_type}")
                return

            # Create order record in DB
            order = Order(
                account_id=account.id,
                instrument_id=signal.instrument_id,
                symbol=signal.symbol,
                side=side,
                order_type=order_type,
                status="filled" if result["status"] == "filled" else "pending",
                quantity=quantity,
                price=signal.price if order_type != "market" else None,
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit,
                strategy_id=signal.strategy_id,
                agent_id=signal.agent_id,
                signal_id=signal.id,
            )
            session.add(order)
            await session.flush()

            # Create trade record
            fill_price = Decimal(str(result.get("avg_fill_price") or result.get("price") or signal.price))
            fill_qty = Decimal(str(result.get("filled_qty") or quantity))
            
            trade = Trade(
                account_id=account.id,
                instrument_id=signal.instrument_id,
                symbol=signal.symbol,
                side=side,
                direction="long" if side == "buy" else "short",
                quantity=fill_qty,
                price=fill_price,
                commission=Decimal("0"),  # Binance commission handled separately
                strategy_id=signal.strategy_id,
                agent_id=signal.agent_id,
                signal_id=signal.id,
            )
            session.add(trade)

            # Update position
            await self._update_position_from_trade(trade, session)

            # Mark signal as executed
            signal.is_executed = True
            signal.executed_at = datetime.now(timezone.utc)
            signal.order_id = order.id

            await self._log_info(
                f"Live order executed: {signal.symbol} {side} {quantity} @ {fill_price}",
                order_id=result.get("order_id"),
                client_order_id=result.get("client_order_id")
            )

        except Exception as e:
            await self._log_error(f"Failed to execute signal for {signal.symbol}: {e}")
            # Mark signal as failed but not executed
            signal.risk_check_passed = False
            signal.risk_check_details = {"error": str(e)}

    async def _manage_open_orders(self):
        """Check and update open orders on Binance."""
        if not self.adapter:
            return

        try:
            open_orders = await self.adapter.execution.get_open_orders()
            
            async with get_db_session() as session:
                # Get pending orders from DB
                result = await session.execute(
                    select(Order).where(Order.status == "pending")
                )
                db_orders = result.scalars().all()

                # Sync status
                binance_order_map = {o.order_id: o for o in open_orders}
                
                for order in db_orders:
                    binance_order = binance_order_map.get(order.id)
                    if not binance_order:
                        # Order not found on Binance - might be filled or cancelled
                        if order.status == "pending":
                            order.status = "filled"  # Assume filled
                            order.filled_at = datetime.now(timezone.utc)
                            order.filled_quantity = order.quantity
                            order.average_fill_price = order.price or Decimal("0")
        except Exception as e:
            await self._log_error(f"Error managing open orders: {e}")

    async def _sync_positions(self):
        """Sync positions with Binance account."""
        if not self.adapter:
            return

        try:
            async with get_db_session() as session:
                # Get all active positions from DB
                result = await session.execute(
                    select(Position).where(Position.closed_at == None)
                )
                positions = result.scalars().all()

                for position in positions:
                    # Get current price from Binance
                    try:
                        current_price = await self.adapter.execution.get_ticker_price(position.symbol)
                        position.current_price = current_price
                        position.mark_price = current_price

                        # Calculate unrealized P&L
                        if position.side == "long":
                            position.unrealized_pnl = (current_price - position.entry_price) * position.quantity
                        else:
                            position.unrealized_pnl = (position.entry_price - current_price) * position.quantity

                        position.total_pnl = position.unrealized_pnl + position.realized_pnl
                    except Exception as e:
                        await self._log_error(f"Error syncing position {position.symbol}: {e}")

        except Exception as e:
            await self._log_error(f"Error syncing positions: {e}")

    async def _check_stop_loss_take_profit(self):
        """Check and execute stop loss / take profit on Binance."""
        if not self.adapter:
            return

        async with get_db_session() as session:
            result = await session.execute(
                select(Position).where(
                    and_(
                        Position.closed_at == None,
                        (Position.stop_loss != None) | (Position.take_profit != None)
                    )
                )
            )
            positions = result.scalars().all()

            for position in positions:
                try:
                    current_price = await self.adapter.execution.get_ticker_price(position.symbol)
                    
                    should_close = False
                    close_reason = ""

                    if position.side == "long":
                        if position.stop_loss and current_price <= position.stop_loss:
                            should_close = True
                            close_reason = "stop_loss"
                        elif position.take_profit and current_price >= position.take_profit:
                            should_close = True
                            close_reason = "take_profit"
                    else:
                        if position.stop_loss and current_price >= position.stop_loss:
                            should_close = True
                            close_reason = "stop_loss"
                        elif position.take_profit and current_price <= position.take_profit:
                            should_close = True
                            close_reason = "take_profit"

                    if should_close:
                        await self._close_position(position, current_price, close_reason, session)

                except Exception as e:
                    await self._log_error(f"Error checking SL/TP for {position.symbol}: {e}")

    async def _close_position(self, position: Position, price: Decimal, reason: str, session):
        """Close a position on Binance."""
        if not self.adapter:
            return

        side = "sell" if position.side == "long" else "buy"
        
        try:
            result = await self.adapter.place_market_order(
                symbol=position.symbol,
                side=side,
                quantity=position.quantity
            )

            # Create closing trade
            trade = Trade(
                account_id=position.account_id,
                instrument_id=position.instrument_id,
                symbol=position.symbol,
                side=side,
                direction="short" if position.side == "long" else "long",
                quantity=position.quantity,
                price=price,
                strategy_id=position.strategy_id,
                agent_id=position.agent_id,
            )
            session.add(trade)

            # Update position
            position.realized_pnl = (price - position.entry_price) * position.quantity if position.side == "long" else (position.entry_price - price) * position.quantity
            position.total_pnl = position.realized_pnl + position.unrealized_pnl
            position.closed_at = datetime.now(timezone.utc)
            position.unrealized_pnl = Decimal("0")

            await self._log_info(f"Position closed: {position.symbol} {reason} @ {price}")

        except Exception as e:
            await self._log_error(f"Failed to close position {position.symbol}: {e}")

    async def _update_position_from_trade(self, trade: Trade, session):
        """Update or create position from trade."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == trade.account_id,
                    Position.instrument_id == trade.instrument_id,
                )
            )
        )
        position = result.scalar_one_or_none()

        if position:
            # Update existing position
            if trade.side == "buy":
                new_qty = position.quantity + trade.quantity
                new_entry = (position.quantity * position.entry_price + trade.quantity * trade.price) / new_qty
                position.quantity = new_qty
                position.entry_price = new_entry
                position.side = "long"
            else:
                new_qty = position.quantity - trade.quantity
                if new_qty <= 0:
                    position.realized_pnl += (trade.price - position.entry_price) * trade.quantity if position.side == "long" else (position.entry_price - trade.price) * trade.quantity
                    position.closed_at = datetime.now(timezone.utc)
                else:
                    position.quantity = new_qty
                position.updated_at = datetime.now(timezone.utc)
        else:
            # Create new position
            position = Position(
                account_id=trade.account_id,
                instrument_id=trade.instrument_id,
                symbol=trade.symbol,
                side="long" if trade.side == "buy" else "short",
                quantity=trade.quantity,
                entry_price=trade.price,
                current_price=trade.price,
                strategy_id=trade.strategy_id,
                agent_id=trade.agent_id,
            )
            session.add(position)

    async def _update_account_info(self):
        """Update account info from Binance."""
        if not self.adapter:
            return

        try:
            account_info = await self.adapter.get_account_balance()
            async with get_db_session() as session:
                result = await session.execute(
                    select(VirtualAccount).where(VirtualAccount.status == AccountStatus.ACTIVE).limit(1)
                )
                account = result.scalar_one_or_none()
                if account:
                    account.current_balance = sum(
                        float(v["free"]) for v in account_info["balances"].values()
                    )
                    account.equity = account.current_balance  # Simplified
                    account.free_margin = account.current_balance
                    account.last_activity_at = datetime.now(timezone.utc)
        except Exception as e:
            await self._log_error(f"Error updating account info: {e}")