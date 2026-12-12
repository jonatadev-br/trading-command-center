"""Advanced backtesting engine with walk-forward analysis and Monte Carlo simulation."""

import asyncio
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum

import numpy as np
import pandas as pd
from sqlalchemy import select, and_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models import (
    Instrument,
    OHLCVData,
    Strategy,
    Backtest,
    BacktestTrade,
    BacktestEquityPoint,
    OptimizationRun,
    VirtualAccount,
    Order,
    Position,
    Trade,
    Signal,
    Timeframe,
    BacktestStatus,
    BacktestMode,
    SignalType,
    OrderSide,
    OrderType,
    OrderStatus,
    PositionSide,
)
from app.services.indicators import calculate_indicators, get_latest_indicators
from app.services.strategies import StrategyEngine, StrategyContext, SignalResult, strategy_engine


@dataclass
class BacktestConfig:
    """Configuration for backtest run."""
    start_date: datetime
    end_date: datetime
    timeframe: Timeframe
    symbols: List[str]
    initial_balance: Decimal = Decimal("100000")
    base_currency: str = "USD"
    spread_pips: Optional[float] = None
    commission_per_lot: Optional[float] = None
    commission_per_share: Optional[float] = None
    slippage_pips: Optional[float] = None
    financing_enabled: bool = True
    execution_delay_ms: int = 50
    fill_model: str = "next_open"
    allow_partial_fills: bool = True
    max_position_size_pct: float = 10.0
    max_positions: int = 10
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    # Walk-forward
    wf_train_window: Optional[int] = None
    wf_test_window: Optional[int] = None
    wf_step: Optional[int] = None
    wf_anchored: bool = True
    # Monte Carlo
    mc_runs: Optional[int] = None
    mc_confidence: float = 0.95


@dataclass
class BacktestState:
    """Current state during backtest."""
    current_time: datetime
    balance: Decimal
    equity: Decimal
    positions: Dict[str, Dict] = field(default_factory=dict)
    orders: List[Dict] = field(default_factory=list)
    trades: List[Dict] = field(default_factory=list)
    equity_curve: List[Dict] = field(default_factory=list)
    daily_pnl: Dict[str, Decimal] = field(default_factory=dict)


class BacktestEngine:
    """Advanced backtesting engine."""

    def __init__(self):
        self._running = False
        self._current_backtest: Optional[Backtest] = None
        self._state: Optional[BacktestState] = None
        self._progress_callback: Optional[Callable] = None

    async def run_backtest(
        self,
        backtest_id: int,
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Run a backtest."""
        self._progress_callback = progress_callback

        async with get_db_session() as session:
            # Load backtest config
            result = await session.execute(
                select(Backtest).where(Backtest.id == backtest_id)
            )
            backtest = result.scalar_one_or_none()
            if not backtest:
                raise ValueError(f"Backtest {backtest_id} not found")

            self._current_backtest = backtest
            backtest.status = BacktestStatus.RUNNING
            backtest.started_at = datetime.now(timezone.utc)
            backtest.progress_pct = 0
            await session.flush()

            try:
                # Prepare config
                config = self._build_config(backtest)

                # Run based on mode
                if backtest.mode == BacktestMode.WALK_FORWARD:
                    results = await self._run_walk_forward(backtest, config, session)
                elif backtest.mode == BacktestMode.MONTE_CARLO:
                    results = await self._run_monte_carlo(backtest, config, session)
                elif backtest.mode == BacktestMode.OPTIMIZATION:
                    results = await self._run_optimization(backtest, config, session)
                else:
                    results = await self._run_simple_backtest(backtest, config, session)

                # Save results
                await self._save_results(backtest, results, session)

                backtest.status = BacktestStatus.COMPLETED
                backtest.completed_at = datetime.now(timezone.utc)
                backtest.duration_seconds = (
                    backtest.completed_at - backtest.started_at
                ).total_seconds()
                backtest.progress_pct = 100

                await session.commit()
                return results

            except Exception as e:
                backtest.status = BacktestStatus.FAILED
                backtest.error_message = str(e)
                backtest.error_traceback = "".join(
                    __import__("traceback").format_exception(type(e), e, e.__traceback__)
                )
                await session.commit()
                raise

    def _build_config(self, backtest: Backtest) -> BacktestConfig:
        """Build backtest config from database model."""
        return BacktestConfig(
            start_date=backtest.start_date,
            end_date=backtest.end_date,
            timeframe=backtest.timeframe,
            symbols=backtest.symbols,
            initial_balance=backtest.initial_balance,
            base_currency=backtest.base_currency,
            spread_pips=backtest.spread_pips,
            commission_per_lot=backtest.commission_per_lot,
            commission_per_share=backtest.commission_per_share,
            slippage_pips=backtest.slippage_pips,
            financing_enabled=backtest.financing_enabled,
            execution_delay_ms=backtest.execution_delay_ms,
            fill_model=backtest.fill_model,
            allow_partial_fills=backtest.allow_partial_fills,
            max_position_size_pct=backtest.max_position_size_pct,
            max_positions=backtest.max_positions,
            stop_loss_pct=backtest.stop_loss_pct,
            take_profit_pct=backtest.take_profit_pct,
            wf_train_window=backtest.wf_train_window,
            wf_test_window=backtest.wf_test_window,
            wf_step=backtest.wf_step,
            wf_anchored=backtest.wf_anchored,
            mc_runs=backtest.mc_runs,
            mc_confidence=backtest.mc_confidence,
        )

    async def _run_simple_backtest(
        self,
        backtest: Backtest,
        config: BacktestConfig,
        session: AsyncSession,
    ) -> Dict[str, Any]:
        """Run simple backtest."""
        # Load market data for all symbols
        market_data = await self._load_market_data(config, session)

        if not market_data:
            raise ValueError("No market data available for backtest")

        # Get strategy
        strategy = await self._load_strategy(backtest.strategy_id, session)

        # Initialize state
        self._state = BacktestState(
            current_time=config.start_date,
            balance=config.initial_balance,
            equity=config.initial_balance,
        )

        # Get all timestamps
        all_timestamps = self._get_all_timestamps(market_data, config)

        total_steps = len(all_timestamps)
        for i, timestamp in enumerate(all_timestamps):
            self._state.current_time = timestamp

            # Update progress
            if self._progress_callback:
                await self._progress_callback(i / total_steps * 100)

            # Update equity curve
            await self._update_equity_curve(config, market_data)

            # Process pending orders
            await self._process_orders(config, market_data)

            # Check stop loss / take profit
            await self._check_stops(config, market_data)

            # Generate signals
            await self._generate_signals(strategy, config, market_data, session)

            # Execute signals
            await self._execute_signals(config, market_data)

        # Final calculations
        return await self._calculate_results(config, market_data)

    async def _run_walk_forward(
        self,
        backtest: Backtest,
        config: BacktestConfig,
        session: AsyncSession,
    ) -> Dict[str, Any]:
        """Run walk-forward analysis."""
        train_window = config.wf_train_window or 252
        test_window = config.wf_test_window or 63
        step = config.wf_step or 63
        anchored = config.wf_anchored

        results = {
            "windows": [],
            "aggregate": {},
        }

        # Generate window boundaries
        windows = self._generate_walkforward_windows(
            config.start_date,
            config.end_date,
            train_window,
            test_window,
            step,
            anchored,
        )

        for i, (train_start, train_end, test_start, test_end) in enumerate(windows):
            # Create sub-config for this window
            window_config = BacktestConfig(
                **{**config.__dict__,
                   "start_date": test_start,
                   "end_date": test_end}
            )

            # Run backtest on test window
            # Use strategy optimized on train window
            # (In practice, would optimize on train then test)

            window_backtest = await self._run_simple_backtest(
                backtest, window_config, session
            )

            results["windows"].append({
                "window": i + 1,
                "train_start": train_start.isoformat(),
                "train_end": train_end.isoformat(),
                "test_start": test_start.isoformat(),
                "test_end": test_end.isoformat(),
                "results": window_backtest,
            })

        # Aggregate results
        results["aggregate"] = self._aggregate_walkforward_results(results["windows"])

        return results

    def _generate_walkforward_windows(
        self,
        start: datetime,
        end: datetime,
        train_window: int,
        test_window: int,
        step: int,
        anchored: bool,
    ) -> List[Tuple[datetime, datetime, datetime, datetime]]:
        """Generate walk-forward window boundaries."""
        windows = []
        current = start

        while current + timedelta(days=train_window + test_window) <= end:
            train_start = start if anchored else current
            train_end = current + timedelta(days=train_window)
            test_start = train_end
            test_end = test_start + timedelta(days=test_window)

            if test_end > end:
                break

            windows.append((train_start, train_end, test_start, test_end))
            current += timedelta(days=step)

        return windows

    def _aggregate_walkforward_results(self, windows: List[Dict]) -> Dict:
        """Aggregate walk-forward results."""
        if not windows:
            return {}

        returns = [w["results"].get("total_return", 0) for w in windows]
        sharpes = [w["results"].get("sharpe_ratio", 0) for w in windows]
        drawdowns = [w["results"].get("max_drawdown", 0) for w in windows]

        return {
            "avg_return": np.mean(returns),
            "std_return": np.std(returns),
            "avg_sharpe": np.mean(sharpes),
            "avg_drawdown": np.mean(drawdowns),
            "max_drawdown": max(drawdowns),
            "win_rate": sum(1 for r in returns if r > 0) / len(returns),
            "consistency": sum(1 for r in returns if r > 0) / len(returns),
        }

    async def _run_monte_carlo(
        self,
        backtest: Backtest,
        config: BacktestConfig,
        session: AsyncSession,
    ) -> Dict[str, Any]:
        """Run Monte Carlo simulation."""
        runs = config.mc_runs or 200
        confidence = config.mc_confidence

        # First run base backtest
        base_results = await self._run_simple_backtest(backtest, config, session)

        # Get trade list for resampling
        trades = base_results.get("trades", [])

        if not trades:
            return {"base": base_results, "monte_carlo": {}}

        # Run simulations
        equity_curves = []
        max_drawdowns = []
        final_equities = []

        for run in range(runs):
            # Resample trades with replacement
            resampled = np.random.choice(trades, size=len(trades), replace=True)

            # Calculate equity curve
            equity = float(config.initial_balance)
            curve = [equity]
            max_dd = 0
            peak = equity

            for trade in resampled:
                equity += trade.get("net_pnl", 0)
                curve.append(equity)
                if equity > peak:
                    peak = equity
                dd = (peak - equity) / peak if peak > 0 else 0
                max_dd = max(max_dd, dd)

            equity_curves.append(curve)
            max_drawdowns.append(max_dd)
            final_equities.append(equity)

        # Calculate statistics
        alpha = (1 - confidence) / 2
        lower_pct = alpha * 100
        upper_pct = (1 - alpha) * 100

        mc_results = {
            "base": base_results,
            "runs": runs,
            "confidence": confidence,
            "final_equity": {
                "mean": np.mean(final_equities),
                "std": np.std(final_equities),
                "percentile_5": np.percentile(final_equities, 5),
                "percentile_95": np.percentile(final_equities, 95),
                "lower_ci": np.percentile(final_equities, lower_pct),
                "upper_ci": np.percentile(final_equities, upper_pct),
            },
            "max_drawdown": {
                "mean": np.mean(max_drawdowns),
                "std": np.std(max_drawdowns),
                "percentile_95": np.percentile(max_drawdowns, 95),
                "worst": max(max_drawdowns),
            },
            "probability_of_profit": sum(1 for e in final_equities if e > float(config.initial_balance)) / runs,
            "equity_curves_sample": equity_curves[:10],  # Sample for visualization
        }

        return mc_results

    async def _run_optimization(
        self,
        backtest: Backtest,
        config: BacktestConfig,
        session: AsyncSession,
    ) -> Dict[str, Any]:
        """Run parameter optimization."""
        # This would be called by OptimizationRun, not directly
        return await self._run_simple_backtest(backtest, config, session)

    async def _load_market_data(
        self,
        config: BacktestConfig,
        session: AsyncSession,
    ) -> Dict[str, List[OHLCVData]]:
        """Load market data for all symbols."""
        market_data = {}

        for symbol in config.symbols:
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()
            if not instrument:
                continue

            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == config.timeframe,
                        OHLCVData.timestamp >= config.start_date,
                        OHLCVData.timestamp <= config.end_date,
                    )
                ).order_by(OHLCVData.timestamp)
            )
            records = result.scalars().all()

            if records:
                market_data[symbol] = list(records)

        return market_data

    def _get_all_timestamps(
        self,
        market_data: Dict[str, List[OHLCVData]],
        config: BacktestConfig,
    ) -> List[datetime]:
        """Get all unique timestamps across all symbols."""
        all_timestamps = set()
        for records in market_data.values():
            for r in records:
                all_timestamps.add(r.timestamp)
        return sorted(all_timestamps)

    async def _load_strategy(self, strategy_id: int, session: AsyncSession) -> StrategyEngine:
        """Load strategy for backtesting."""
        return strategy_engine

    async def _update_equity_curve(
        self,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
    ):
        """Update equity curve point."""
        if not self._state:
            return

        # Calculate current equity
        equity = self._state.balance
        for symbol, pos in self._state.positions.items():
            # Find current price
            price = self._get_price_at_time(market_data.get(symbol, []), self._state.current_time)
            if price:
                if pos["side"] == "long":
                    equity += (Decimal(str(price)) - pos["entry_price"]) * pos["quantity"]
                else:
                    equity += (pos["entry_price"] - Decimal(str(price))) * pos["quantity"]

        self._state.equity = equity

        # Record equity point
        drawdown = Decimal("0")
        if self._state.equity_curve:
            peak = max(float(p["equity"]) for p in self._state.equity_curve)
            if peak > 0:
                drawdown = Decimal(str(peak - float(equity)))

        self._state.equity_curve.append({
            "timestamp": self._state.current_time,
            "balance": self._state.balance,
            "equity": equity,
            "drawdown": drawdown,
            "drawdown_pct": float(drawdown) / peak * 100 if peak > 0 else 0,
            "open_positions": len(self._state.positions),
        })

    def _get_price_at_time(
        self,
        records: List[OHLCVData],
        timestamp: datetime,
    ) -> Optional[float]:
        """Get price at or before timestamp."""
        for r in reversed(records):
            if r.timestamp <= timestamp:
                return float(r.close)
        return None

    async def _process_orders(
        self,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
    ):
        """Process pending orders."""
        if not self._state:
            return

        filled_orders = []
        for order in self._state.orders:
            if order["status"] != "pending":
                continue

            records = market_data.get(order["symbol"], [])
            price = self._get_price_at_time(records, self._state.current_time)
            if not price:
                continue

            # Check fill conditions
            should_fill = False
            fill_price = Decimal(str(price))

            if order["order_type"] == "market":
                should_fill = True
                # Apply slippage
                if config.slippage_pips:
                    slippage = Decimal(str(config.slippage_pips)) * Decimal("0.0001")
                    if order["side"] == "buy":
                        fill_price += slippage
                    else:
                        fill_price -= slippage

            elif order["order_type"] == "limit":
                if order["side"] == "buy":
                    # Check if low <= limit price
                    low = self._get_low_at_time(records, self._state.current_time)
                    if low and low <= float(order["price"]):
                        should_fill = True
                        fill_price = Decimal(str(order["price"]))
                else:
                    # Check if high >= limit price
                    high = self._get_high_at_time(records, self._state.current_time)
                    if high and high >= float(order["price"]):
                        should_fill = True
                        fill_price = Decimal(str(order["price"]))

            elif order["order_type"] == "stop":
                if order["side"] == "buy":
                    high = self._get_high_at_time(records, self._state.current_time)
                    if high and high >= float(order["stop_price"]):
                        should_fill = True
                        fill_price = Decimal(str(order["stop_price"]))
                else:
                    low = self._get_low_at_time(records, self._state.current_time)
                    if low and low <= float(order["stop_price"]):
                        should_fill = True
                        fill_price = Decimal(str(order["stop_price"]))

            if should_fill:
                # Apply commission
                commission = self._calculate_commission(config, order, fill_price)

                # Create trade
                trade = {
                    "symbol": order["symbol"],
                    "side": order["side"],
                    "quantity": order["quantity"],
                    "price": fill_price,
                    "commission": commission,
                    "timestamp": self._state.current_time,
                    "order_id": order["id"],
                }
                self._state.trades.append(trade)

                # Update position
                await self._update_position_from_trade(trade)

                # Update balance
                self._state.balance -= commission

                order["status"] = "filled"
                order["filled_price"] = fill_price
                order["filled_at"] = self._state.current_time
                filled_orders.append(order)

        # Remove filled orders
        self._state.orders = [o for o in self._state.orders if o["status"] == "pending"]

    def _get_low_at_time(self, records: List[OHLCVData], timestamp: datetime) -> Optional[float]:
        for r in reversed(records):
            if r.timestamp <= timestamp:
                return float(r.low)
        return None

    def _get_high_at_time(self, records: List[OHLCVData], timestamp: datetime) -> Optional[float]:
        for r in reversed(records):
            if r.timestamp <= timestamp:
                return float(r.high)
        return None

    def _calculate_commission(
        self,
        config: BacktestConfig,
        order: Dict,
        price: Decimal,
    ) -> Decimal:
        """Calculate commission for a trade."""
        if config.commission_per_lot:
            return Decimal(str(config.commission_per_lot)) * order["quantity"]
        elif config.commission_per_share:
            return Decimal(str(config.commission_per_share)) * order["quantity"]
        return Decimal("0")

    async def _update_position_from_trade(self, trade: Dict):
        """Update position from trade."""
        if not self._state:
            return

        symbol = trade["symbol"]
        side = "long" if trade["side"] == "buy" else "short"
        qty = trade["quantity"]
        price = trade["price"]

        if symbol in self._state.positions:
            pos = self._state.positions[symbol]
            if pos["side"] == side:
                # Add to position
                total_qty = pos["quantity"] + qty
                pos["entry_price"] = (
                    pos["entry_price"] * pos["quantity"] + price * qty
                ) / total_qty
                pos["quantity"] = total_qty
            else:
                # Reduce or flip position
                if qty >= pos["quantity"]:
                    # Flip
                    remaining = qty - pos["quantity"]
                    pos["side"] = side
                    pos["quantity"] = remaining
                    pos["entry_price"] = price
                else:
                    # Reduce
                    pos["quantity"] -= qty
        else:
            # New position
            self._state.positions[symbol] = {
                "side": side,
                "quantity": qty,
                "entry_price": price,
            }

    async def _check_stops(
        self,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
    ):
        """Check stop loss and take profit."""
        if not self._state:
            return

        for symbol, pos in list(self._state.positions.items()):
            records = market_data.get(symbol, [])
            if not records:
                continue

            high = self._get_high_at_time(records, self._state.current_time)
            low = self._get_low_at_time(records, self._state.current_time)
            if high is None or low is None:
                continue

            should_close = False
            close_price = None
            reason = ""

            # Check strategy-level stops
            if config.stop_loss_pct:
                sl_price = pos["entry_price"] * (1 - Decimal(str(config.stop_loss_pct / 100)))
                if pos["side"] == "long" and low <= float(sl_price):
                    should_close = True
                    close_price = sl_price
                    reason = "stop_loss"
                elif pos["side"] == "short" and high >= float(sl_price):
                    should_close = True
                    close_price = sl_price
                    reason = "stop_loss"

            if config.take_profit_pct and not should_close:
                tp_price = pos["entry_price"] * (1 + Decimal(str(config.take_profit_pct / 100)))
                if pos["side"] == "long" and high >= float(tp_price):
                    should_close = True
                    close_price = tp_price
                    reason = "take_profit"
                elif pos["side"] == "short" and low <= float(tp_price):
                    should_close = True
                    close_price = tp_price
                    reason = "take_profit"

            # Check position-level stops (from signal)
            if pos.get("stop_loss") and not should_close:
                if pos["side"] == "long" and low <= float(pos["stop_loss"]):
                    should_close = True
                    close_price = pos["stop_loss"]
                    reason = "stop_loss"
                elif pos["side"] == "short" and high >= float(pos["stop_loss"]):
                    should_close = True
                    close_price = pos["stop_loss"]
                    reason = "stop_loss"

            if pos.get("take_profit") and not should_close:
                if pos["side"] == "long" and high >= float(pos["take_profit"]):
                    should_close = True
                    close_price = pos["take_profit"]
                    reason = "take_profit"
                elif pos["side"] == "short" and low <= float(pos["take_profit"]):
                    should_close = True
                    close_price = pos["take_profit"]
                    reason = "take_profit"

            if should_close:
                # Close position
                trade = {
                    "symbol": symbol,
                    "side": "sell" if pos["side"] == "long" else "buy",
                    "quantity": pos["quantity"],
                    "price": close_price,
                    "commission": self._calculate_commission(config, {"quantity": pos["quantity"]}, close_price),
                    "timestamp": self._state.current_time,
                    "exit_reason": reason,
                }
                self._state.trades.append(trade)
                self._state.balance -= trade["commission"]
                del self._state.positions[symbol]

    async def _generate_signals(
        self,
        strategy_engine: StrategyEngine,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
        session: AsyncSession,
    ):
        """Generate signals for all symbols."""
        # This would call the strategy engine to generate signals
        # For backtesting, we need to simulate the strategy on historical data
        pass

    async def _execute_signals(
        self,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
    ):
        """Execute generated signals."""
        # Convert signals to orders
        pass

    async def _calculate_results(
        self,
        config: BacktestConfig,
        market_data: Dict[str, List[OHLCVData]],
    ) -> Dict[str, Any]:
        """Calculate final backtest results."""
        if not self._state:
            return {}

        trades = self._state.trades
        equity_curve = self._state.equity_curve

        if not trades:
            return {
                "total_return": 0,
                "total_trades": 0,
                "equity_curve": [],
            }

        # Calculate metrics
        pnls = []
        for trade in trades:
            # Find entry trade for P&L calculation
            # Simplified - would match entry/exit
            pnls.append(0)  # Placeholder

        # Equity curve returns
        eq_values = [float(p["equity"]) for p in equity_curve]
        returns = np.diff(eq_values) / eq_values[:-1] if len(eq_values) > 1 else []

        total_return = (eq_values[-1] - eq_values[0]) / eq_values[0] * 100 if eq_values else 0

        # Annual return
        days = (config.end_date - config.start_date).days
        annual_return = total_return * 365 / days if days > 0 else 0

        # Volatility
        volatility = np.std(returns) * np.sqrt(252) if len(returns) > 1 else 0

        # Sharpe
        sharpe = np.mean(returns) / np.std(returns) * np.sqrt(252) if len(returns) > 1 and np.std(returns) > 0 else 0

        # Max drawdown
        peak = eq_values[0]
        max_dd = 0
        for eq in eq_values:
            if eq > peak:
                peak = eq
            dd = (peak - eq) / peak * 100 if peak > 0 else 0
            max_dd = max(max_dd, dd)

        # Trade stats
        # (Would calculate from matched entry/exit trades)

        return {
            "total_return": total_return,
            "annual_return": annual_return,
            "volatility": volatility,
            "sharpe_ratio": sharpe,
            "max_drawdown": max_dd,
            "total_trades": len(trades),
            "equity_curve": equity_curve,
            "trades": trades,
        }

    async def _save_results(
        self,
        backtest: Backtest,
        results: Dict[str, Any],
        session: AsyncSession,
    ):
        """Save backtest results to database."""
        # Update backtest summary
        backtest.total_return = results.get("total_return")
        backtest.annual_return = results.get("annual_return")
        backtest.volatility = results.get("volatility")
        backtest.sharpe_ratio = results.get("sharpe_ratio")
        backtest.max_drawdown = results.get("max_drawdown")
        backtest.total_trades = results.get("total_trades", 0)

        # Save trades
        for i, trade in enumerate(results.get("trades", [])):
            bt_trade = BacktestTrade(
                backtest_id=backtest.id,
                trade_number=i + 1,
                symbol=trade.get("symbol", ""),
                direction="long" if trade.get("side") == "buy" else "short",
                entry_date=trade.get("timestamp"),
                entry_price=trade.get("price"),
                quantity=trade.get("quantity"),
                commission=trade.get("commission", Decimal("0")),
                net_pnl=Decimal("0"),  # Would calculate properly
                exit_reason=trade.get("exit_reason"),
            )
            session.add(bt_trade)

        # Save equity curve
        for point in results.get("equity_curve", []):
            eq_point = BacktestEquityPoint(
                backtest_id=backtest.id,
                timestamp=point["timestamp"],
                balance=point["balance"],
                equity=point["equity"],
                drawdown=point["drawdown"],
                drawdown_pct=point["drawdown_pct"],
                open_positions=point["open_positions"],
            )
            session.add(eq_point)


# Global backtest engine
backtest_engine = BacktestEngine()