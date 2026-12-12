"""Paper trading engine with virtual accounts and realistic simulation."""

import asyncio
import uuid
from datetime import datetime, timezone, date
from decimal import Decimal
from typing import Dict, List, Optional, Any
from enum import Enum

from sqlalchemy import select, and_, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models import (
    VirtualAccount,
    Order,
    Position,
    Trade,
    EquityCurvePoint,
    Instrument,
    OHLCVData,
    Signal,
    Strategy,
    Agent,
    AccountType,
    AccountStatus,
    OrderSide,
    OrderType,
    OrderStatus,
    PositionSide,
    SignalType,
    Timeframe,
)
from app.services.risk_engine import risk_engine


class PaperTradingEngine:
    """Paper trading engine for simulated trading."""

    def __init__(self):
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._account_tasks: Dict[int, asyncio.Task] = {}
        self._price_cache: Dict[str, Decimal] = {}

    async def start(self):
        """Start paper trading engine."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())

        # Start all active accounts
        async with get_db_session() as session:
            result = await session.execute(
                select(VirtualAccount).where(
                    and_(
                        VirtualAccount.status == AccountStatus.ACTIVE,
                        VirtualAccount.account_type == AccountType.PAPER,
                    )
                )
            )
            accounts = result.scalars().all()

            for account in accounts:
                await self._start_account(account.id)

    async def stop(self):
        """Stop paper trading engine."""
        if not self._running:
            return
        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        # Stop all account tasks
        for task in self._account_tasks.values():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._account_tasks.clear()

    async def _run_loop(self):
        """Main loop - updates equity curves and snapshots."""
        try:
            while self._running:
                start = datetime.now(timezone.utc)

                try:
                    await self._update_all_equity_curves()
                    await self._create_portfolio_snapshots()
                except Exception as e:
                    print(f"Paper trading engine error: {e}")

                elapsed = (datetime.now(timezone.utc) - start).total_seconds()
                await asyncio.sleep(max(0, 60 - elapsed))  # Every minute
        except asyncio.CancelledError:
            pass

    async def create_account(
        self,
        name: str,
        initial_balance: Decimal = Decimal("100000"),
        base_currency: str = "USD",
        max_daily_loss: Optional[Decimal] = None,
        max_drawdown_pct: Optional[float] = None,
        max_positions: int = 20,
        max_leverage: float = 10.0,
        auto_close_on_risk: bool = True,
        simulate_latency_ms: int = 50,
        simulate_slippage: bool = True,
        description: Optional[str] = None,
    ) -> VirtualAccount:
        """Create a new virtual account."""
        async with get_db_session() as session:
            account = VirtualAccount(
                name=name,
                account_type=AccountType.PAPER,
                status=AccountStatus.ACTIVE,
                initial_balance=initial_balance,
                base_currency=base_currency,
                current_balance=initial_balance,
                equity=initial_balance,
                free_margin=initial_balance,
                used_margin=Decimal("0"),
                max_daily_loss=max_daily_loss,
                max_drawdown_pct=max_drawdown_pct,
                max_positions=max_positions,
                max_leverage=max_leverage,
                peak_equity=initial_balance,
                auto_close_on_risk=auto_close_on_risk,
                simulate_latency_ms=simulate_latency_ms,
                simulate_slippage=simulate_slippage,
                description=description,
            )
            session.add(account)
            await session.flush()

            # Create initial equity curve point
            eq_point = EquityCurvePoint(
                account_id=account.id,
                timestamp=datetime.now(timezone.utc),
                balance=initial_balance,
                equity=initial_balance,
                drawdown=Decimal("0"),
                drawdown_pct=0.0,
                open_positions=0,
                daily_pnl=Decimal("0"),
            )
            session.add(eq_point)

            await session.commit()
            await session.refresh(account)

            # Start account monitoring
            await self._start_account(account.id)

            return account

    async def _start_account(self, account_id: int):
        """Start monitoring an account."""
        if account_id in self._account_tasks:
            return

        self._account_tasks[account_id] = asyncio.create_task(
            self._account_loop(account_id)
        )

    async def _account_loop(self, account_id: int):
        """Per-account monitoring loop."""
        try:
            while self._running:
                await self._process_account(account_id)
                await asyncio.sleep(5)  # 5 second tick
        except asyncio.CancelledError:
            pass
        except Exception as e:
            print(f"Account {account_id} loop error: {e}")

    async def _process_account(self, account_id: int):
        """Process single account - update positions, check orders, etc."""
        async with get_db_session() as session:
            # Get account
            result = await session.execute(
                select(VirtualAccount).where(VirtualAccount.id == account_id)
            )
            account = result.scalar_one_or_none()
            if not account or account.status != AccountStatus.ACTIVE:
                return

            # Update position prices
            await self._update_position_prices(account, session)

            # Check pending orders
            await self._check_pending_orders(account, session)

            # Check stop loss / take profit
            await self._check_position_stops(account, session)

            # Update equity
            await self._update_account_equity(account, session)

            # Check risk limits
            await self._check_account_risk(account, session)

    async def _update_position_prices(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Update current prices for all open positions."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        for position in positions:
            # Get latest price
            price = await self._get_latest_price(position.instrument_id, session)
            if price:
                position.current_price = price
                position.mark_price = price

                # Calculate unrealized P&L
                if position.side == "long":
                    position.unrealized_pnl = (
                        price - position.entry_price
                    ) * position.quantity
                else:
                    position.unrealized_pnl = (
                        position.entry_price - price
                    ) * position.quantity

                position.total_pnl = position.unrealized_pnl + position.realized_pnl

    async def _get_latest_price(
        self,
        instrument_id: int,
        session: AsyncSession,
    ) -> Optional[Decimal]:
        """Get latest price for instrument."""
        # Check cache first
        cache_key = f"price_{instrument_id}"
        if cache_key in self._price_cache:
            return self._price_cache[cache_key]

        result = await session.execute(
            select(OHLCVData).where(
                and_(
                    OHLCVData.instrument_id == instrument_id,
                    OHLCVData.timeframe == Timeframe.MINUTE_1,
                )
            ).order_by(OHLCVData.timestamp.desc()).limit(1)
        )
        candle = result.scalar_one_or_none()

        if candle:
            self._price_cache[cache_key] = candle.close
            return candle.close

        return None

    async def _check_pending_orders(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Check and fill pending orders."""
        result = await session.execute(
            select(Order).where(
                and_(
                    Order.account_id == account.id,
                    Order.status == OrderStatus.PENDING,
                )
            )
        )
        orders = result.scalars().all()

        for order in orders:
            await self._try_fill_order(order, session)

    async def _try_fill_order(
        self,
        order: Order,
        session: AsyncSession,
    ):
        """Try to fill a pending order."""
        # Get current market data
        price = await self._get_latest_price(order.instrument_id, session)
        if not price:
            return

        # Get OHLCV for high/low
        result = await session.execute(
            select(OHLCVData).where(
                and_(
                    OHLCVData.instrument_id == order.instrument_id,
                    OHLCVData.timeframe == Timeframe.MINUTE_1,
                )
            ).order_by(OHLCVData.timestamp.desc()).limit(1)
        )
        candle = result.scalar_one_or_none()

        high = candle.high if candle else price
        low = candle.low if candle else price

        should_fill = False
        fill_price = price

        # Simulate latency
        account = await session.get(VirtualAccount, order.account_id)
        if account and account.simulate_latency_ms > 0:
            await asyncio.sleep(account.simulate_latency_ms / 1000)

        if order.order_type == OrderType.MARKET:
            should_fill = True
            fill_price = price

            # Apply slippage
            if account and account.simulate_slippage:
                slippage = Decimal("0.0001")  # 1 pip default
                if order.side == OrderSide.BUY:
                    fill_price += slippage
                else:
                    fill_price -= slippage

        elif order.order_type == OrderType.LIMIT:
            if order.side == OrderSide.BUY and low <= order.price:
                should_fill = True
                fill_price = order.price
            elif order.side == OrderSide.SELL and high >= order.price:
                should_fill = True
                fill_price = order.price

        elif order.order_type == OrderType.STOP:
            if order.side == OrderSide.BUY and high >= order.stop_price:
                should_fill = True
                fill_price = order.stop_price
            elif order.side == OrderSide.SELL and low <= order.stop_price:
                should_fill = True
                fill_price = order.stop_price

        if should_fill:
            await self._fill_order(order, fill_price, session)

    async def _fill_order(
        self,
        order: Order,
        fill_price: Decimal,
        session: AsyncSession,
    ):
        """Fill an order."""
        order.status = OrderStatus.FILLED
        order.filled_quantity = order.quantity
        order.remaining_quantity = Decimal("0")
        order.average_fill_price = fill_price
        order.filled_at = datetime.now(timezone.utc)

        # Calculate commission
        instrument = await session.get(Instrument, order.instrument_id)
        commission = Decimal("0")
        if instrument:
            if instrument.commission_per_lot:
                commission = instrument.commission_per_lot * order.quantity
            elif instrument.commission_per_share:
                commission = instrument.commission_per_share * order.quantity

        order.commission = commission

        # Create trade record
        trade = Trade(
            account_id=order.account_id,
            instrument_id=order.instrument_id,
            symbol=order.symbol,
            side=order.side.value,
            direction="long" if order.side == OrderSide.BUY else "short",
            quantity=order.quantity,
            price=fill_price,
            commission=commission,
            strategy_id=order.strategy_id,
            agent_id=order.agent_id,
            signal_id=order.signal_id,
        )
        session.add(trade)

        # Update position
        await self._update_position_from_trade(trade, order, session)

        # Update account balance
        account = await session.get(VirtualAccount, order.account_id)
        if account:
            account.current_balance -= commission
            account.last_activity_at = datetime.now(timezone.utc)

        # Mark signal as executed
        if order.signal_id:
            signal = await session.get(Signal, order.signal_id)
            if signal:
                signal.is_executed = True
                signal.executed_at = datetime.now(timezone.utc)
                signal.order_id = order.id

    async def _update_position_from_trade(
        self,
        trade: Trade,
        order: Order,
        session: AsyncSession,
    ):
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
                new_entry = (
                    position.quantity * position.entry_price + trade.quantity * trade.price
                ) / new_qty
                position.quantity = new_qty
                position.entry_price = new_entry
                position.side = "long"
            else:
                new_qty = position.quantity - trade.quantity
                if new_qty <= 0:
                    # Position closed
                    realized = (position.entry_price - trade.price) * trade.quantity
                    if position.side == "short":
                        realized = (trade.price - position.entry_price) * trade.quantity

                    position.realized_pnl += realized
                    position.closed_at = datetime.now(timezone.utc)
                else:
                    position.quantity = new_qty

                position.realized_pnl += realized if 'realized' in locals() else Decimal("0")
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
                mark_price=trade.price,
                strategy_id=trade.strategy_id,
                agent_id=trade.agent_id,
            )
            session.add(position)

    async def _check_position_stops(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Check stop loss and take profit for positions."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        for position in positions:
            price = await self._get_latest_price(position.instrument_id, session)
            if not price:
                continue

            # Get high/low for stop checking
            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == position.instrument_id,
                        OHLCVData.timeframe == Timeframe.MINUTE_1,
                    )
                ).order_by(OHLCVData.timestamp.desc()).limit(1)
            )
            candle = result.scalar_one_or_none()
            high = candle.high if candle else price
            low = candle.low if candle else price

            should_close = False
            close_reason = ""

            if position.side == "long":
                if position.stop_loss and low <= position.stop_loss:
                    should_close = True
                    close_reason = "stop_loss"
                elif position.take_profit and high >= position.take_profit:
                    should_close = True
                    close_reason = "take_profit"
            else:
                if position.stop_loss and high >= position.stop_loss:
                    should_close = True
                    close_reason = "stop_loss"
                elif position.take_profit and low <= position.take_profit:
                    should_close = True
                    close_reason = "take_profit"

            if should_close:
                # Create closing order
                close_order = Order(
                    account_id=account.id,
                    instrument_id=position.instrument_id,
                    symbol=position.symbol,
                    side=OrderSide.SELL if position.side == "long" else OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    status=OrderStatus.PENDING,
                    quantity=position.quantity,
                    strategy_id=position.strategy_id,
                    agent_id=position.agent_id,
                )
                session.add(close_order)
                await session.flush()
                await self._fill_order(close_order, price, session)
                position.closed_at = datetime.now(timezone.utc)

    async def _update_account_equity(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Update account equity and margin."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        used_margin = Decimal("0")
        unrealized_pnl = Decimal("0")

        for pos in positions:
            # Simplified margin calculation
            pos_value = pos.quantity * pos.current_price
            used_margin += pos_value / Decimal(str(pos.leverage or 1))
            unrealized_pnl += pos.unrealized_pnl

        account.used_margin = used_margin
        account.free_margin = account.equity - used_margin
        account.equity = account.current_balance + unrealized_pnl

        # Update drawdown
        if account.equity > account.peak_equity:
            account.peak_equity = account.equity

        account.current_drawdown = account.peak_equity - account.equity

    async def _check_account_risk(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Check account risk limits."""
        # Daily loss
        today = date.today()
        result = await session.execute(
            select(func.sum(Trade.pnl)).where(
                and_(
                    Trade.account_id == account.id,
                    func.date(Trade.executed_at) == today,
                )
            )
        )
        daily_pnl = result.scalar() or Decimal("0")

        if account.max_daily_loss and daily_pnl < 0:
            if abs(daily_pnl) >= account.max_daily_loss:
                await self._trigger_account_stop(account, "daily_loss_limit", session)

        # Max drawdown
        if account.max_drawdown_pct and account.peak_equity > 0:
            dd_pct = float(account.current_drawdown) / float(account.peak_equity) * 100
            if dd_pct >= account.max_drawdown_pct:
                await self._trigger_account_stop(account, "max_drawdown", session)

    async def _trigger_account_stop(
        self,
        account: VirtualAccount,
        reason: str,
        session: AsyncSession,
    ):
        """Stop account due to risk limit."""
        account.status = AccountStatus.SUSPENDED

        # Close all positions
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        for pos in positions:
            price = await self._get_latest_price(pos.instrument_id, session)
            if price:
                close_order = Order(
                    account_id=account.id,
                    instrument_id=pos.instrument_id,
                    symbol=pos.symbol,
                    side=OrderSide.SELL if pos.side == "long" else OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    status=OrderStatus.PENDING,
                    quantity=pos.quantity,
                )
                session.add(close_order)
                await session.flush()
                await self._fill_order(close_order, price, session)
                pos.closed_at = datetime.now(timezone.utc)

        # Log event
        from app.models import AuditLog, AuditEventType
        audit = AuditLog(
            event_type=AuditEventType.RISK_VIOLATION.value,
            event_id=str(uuid.uuid4()),
            actor_type="paper_trading_engine",
            actor_id="risk_manager",
            account_id=account.id,
            action="account_stopped",
            description=f"Account stopped due to {reason}",
            success=True,
        )
        session.add(audit)

    async def _update_all_equity_curves(self):
        """Update equity curves for all active accounts."""
        async with get_db_session() as session:
            result = await session.execute(
                select(VirtualAccount).where(VirtualAccount.status == AccountStatus.ACTIVE)
            )
            accounts = result.scalars().all()

            for account in accounts:
                await self._record_equity_point(account, session)

    async def _record_equity_point(
        self,
        account: VirtualAccount,
        session: AsyncSession,
    ):
        """Record equity curve point."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        unrealized = sum(p.unrealized_pnl for p in positions)
        daily_pnl = account.current_balance - account.initial_balance  # Simplified

        eq_point = EquityCurvePoint(
            account_id=account.id,
            timestamp=datetime.now(timezone.utc),
            balance=account.current_balance,
            equity=account.equity,
            drawdown=account.current_drawdown,
            drawdown_pct=float(account.current_drawdown) / float(account.peak_equity) * 100 if account.peak_equity > 0 else 0,
            open_positions=len(positions),
            daily_pnl=daily_pnl,
        )
        session.add(eq_point)

    async def _create_portfolio_snapshots(self):
        """Create portfolio snapshots."""
        # This is handled by risk engine
        pass

    async def place_order(
        self,
        account_id: int,
        symbol: str,
        side: OrderSide,
        order_type: OrderType,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        stop_loss: Optional[Decimal] = None,
        take_profit: Optional[Decimal] = None,
        strategy_id: Optional[int] = None,
        agent_id: Optional[int] = None,
    ) -> Order:
        """Place a new order."""
        async with get_db_session() as session:
            # Get instrument
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()
            if not instrument:
                raise ValueError(f"Instrument {symbol} not found")

            # Get account
            account = await session.get(VirtualAccount, account_id)
            if not account or account.status != AccountStatus.ACTIVE:
                raise ValueError("Account not found or not active")

            # Check risk
            signal = Signal(
                instrument_id=instrument.id,
                symbol=symbol,
                signal_type=SignalType.ENTRY_LONG if side == OrderSide.BUY else SignalType.ENTRY_SHORT,
                price=price or Decimal("0"),
                stop_loss=stop_loss,
                take_profit=take_profit,
                suggested_quantity=quantity,
                strategy_id=strategy_id,
                agent_id=agent_id,
            )

            passed, details = await risk_engine.check_signal(signal)
            if not passed:
                raise ValueError(f"Order rejected by risk engine: {details}")

            # Create order
            order = Order(
                account_id=account_id,
                instrument_id=instrument.id,
                symbol=symbol,
                side=side.value,
                order_type=order_type.value,
                status=OrderStatus.PENDING,
                quantity=quantity,
                price=price,
                stop_price=stop_price,
                stop_loss=stop_loss,
                take_profit=take_profit,
                strategy_id=strategy_id,
                agent_id=agent_id,
            )
            session.add(order)
            await session.commit()
            await session.refresh(order)

            return order

    async def cancel_order(self, order_id: int) -> bool:
        """Cancel a pending order."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Order).where(
                    and_(
                        Order.id == order_id,
                        Order.status == OrderStatus.PENDING,
                    )
                )
            )
            order = result.scalar_one_or_none()
            if not order:
                return False

            order.status = OrderStatus.CANCELLED
            order.cancelled_at = datetime.now(timezone.utc)
            await session.commit()
            return True

    async def close_position(self, position_id: int) -> bool:
        """Close a position manually."""
        async with get_db_session() as session:
            position = await session.get(Position, position_id)
            if not position or position.closed_at:
                return False

            price = await self._get_latest_price(position.instrument_id, session)
            if not price:
                return False

            close_order = Order(
                account_id=position.account_id,
                instrument_id=position.instrument_id,
                symbol=position.symbol,
                side=OrderSide.SELL if position.side == "long" else OrderSide.BUY,
                order_type=OrderType.MARKET,
                status=OrderStatus.PENDING,
                quantity=position.quantity,
                strategy_id=position.strategy_id,
                agent_id=position.agent_id,
            )
            session.add(close_order)
            await session.flush()
            await self._fill_order(close_order, price, session)
            position.closed_at = datetime.now(timezone.utc)
            await session.commit()
            return True

    async def get_account_summary(self, account_id: int) -> Dict[str, Any]:
        """Get account summary."""
        async with get_db_session() as session:
            account = await session.get(VirtualAccount, account_id)
            if not account:
                return {}

            result = await session.execute(
                select(Position).where(
                    and_(
                        Position.account_id == account_id,
                        Position.closed_at == None,
                    )
                )
            )
            positions = result.scalars().all()

            result = await session.execute(
                select(Trade).where(Trade.account_id == account_id)
                .order_by(Trade.executed_at.desc()).limit(50)
            )
            trades = result.scalars().all()

            return {
                "account": {
                    "id": account.id,
                    "name": account.name,
                    "status": account.status.value,
                    "balance": float(account.current_balance),
                    "equity": float(account.equity),
                    "free_margin": float(account.free_margin),
                    "used_margin": float(account.used_margin),
                    "drawdown": float(account.current_drawdown),
                    "drawdown_pct": float(account.current_drawdown) / float(account.peak_equity) * 100 if account.peak_equity > 0 else 0,
                },
                "positions": [
                    {
                        "symbol": p.symbol,
                        "side": p.side,
                        "quantity": float(p.quantity),
                        "entry_price": float(p.entry_price),
                        "current_price": float(p.current_price),
                        "unrealized_pnl": float(p.unrealized_pnl),
                        "stop_loss": float(p.stop_loss) if p.stop_loss else None,
                        "take_profit": float(p.take_profit) if p.take_profit else None,
                    }
                    for p in positions
                ],
                "recent_trades": [
                    {
                        "symbol": t.symbol,
                        "side": t.side,
                        "quantity": float(t.quantity),
                        "price": float(t.price),
                        "pnl": float(t.pnl),
                        "timestamp": t.executed_at.isoformat(),
                    }
                    for t in trades
                ],
            }


# Global paper trading engine
paper_trading_engine = PaperTradingEngine()