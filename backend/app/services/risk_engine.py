"""Centralized risk management engine."""

import asyncio
import uuid
from datetime import datetime, timezone, date
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum

from sqlalchemy import select, and_, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models import (
    VirtualAccount,
    Position,
    Trade,
    Order,
    RiskRule,
    RiskCheck,
    RiskViolation,
    KillSwitch,
    PortfolioSnapshot,
    Instrument,
    Signal,
    RiskRuleType,
    RiskRuleScope,
    RiskViolationAction,
    RiskCheckResult,
    AuditEventType,
    KillSwitchStatus,
)
from app.agents.base import agent_manager


class RiskEngine:
    """Centralized risk management engine with absolute authority."""

    def __init__(self):
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self.kill_switch_active = False
        self.risk_cache: Dict[str, Any] = {}
        self.circuit_breaker_count: int = 0
        self.circuit_breaker_threshold: int = 5
        self.circuit_breaker_reset_time: Optional[datetime] = None
        self.circuit_breaker_lockout_minutes: int = 15
        self.rejection_history: List[Dict[str, Any]] = []
        self.max_rejection_history: int = 100

    async def start(self):
        """Start risk engine."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        await self._load_kill_switch()

    async def stop(self):
        """Stop risk engine."""
        if not self._running:
            return
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def start(self):
        """Start risk engine."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        await self._load_kill_switch()

    async def stop(self):
        """Stop risk engine."""
        if not self._running:
            return
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _run_loop(self):
        """Main risk monitoring loop."""
        try:
            while self._running:
                start = datetime.now(timezone.utc)

                try:
                    # Check circuit breaker before running risk checks
                    if self._is_circuit_breaker_active():
                        await asyncio.sleep(60)
                        continue

                    await self._check_all_accounts()
                    await self._check_kill_switch()
                    await self._update_portfolio_snapshots()

                    # Reset circuit breaker counter on successful cycle
                    if self.circuit_breaker_count > 0:
                        self.circuit_breaker_count = max(0, self.circuit_breaker_count - 1)

                except Exception as e:
                    print(f"Risk engine error: {e}")
                    self.circuit_breaker_count += 1
                    if self.circuit_breaker_count >= self.circuit_breaker_threshold:
                        self.circuit_breaker_reset_time = datetime.now(timezone.utc) + timedelta(minutes=self.circuit_breaker_lockout_minutes)
                        await self._log_circuit_breaker_activated()

                elapsed = (datetime.now(timezone.utc) - start).total_seconds()
                await asyncio.sleep(max(0, 60 - elapsed))  # Run every minute
        except asyncio.CancelledError:
            pass

    def _is_circuit_breaker_active(self) -> bool:
        """Check if circuit breaker is currently active (lockout period)."""
        if self.circuit_breaker_count < self.circuit_breaker_threshold:
            return False
        if self.circuit_breaker_reset_time is None:
            return False
        if datetime.now(timezone.utc) >= self.circuit_breaker_reset_time:
            # Lockout period expired, reset counter
            self.circuit_breaker_count = 0
            self.circuit_breaker_reset_time = None
            return False
        return True

    async def _log_circuit_breaker_activated(self):
        """Log circuit breaker activation."""
        async with get_db_session() as session:
            await self._log_warning(
                None, None,
                f"CIRCUIT BREAKER ACTIVATED: {self.circuit_breaker_count} consecutive errors. "
                f"Risk engine locked out for {self.circuit_breaker_lockout_minutes} minutes."
            )

    async def _load_kill_switch(self):
        """Load kill switch status from database."""
        async with get_db_session() as session:
            result = await session.execute(
                select(KillSwitch).where(KillSwitch.status == KillSwitchStatus.ACTIVE)
            )
            ks = result.scalar_one_or_none()
            self.kill_switch_active = ks is not None

    async def check_signal(self, signal: Signal) -> Tuple[bool, Dict[str, Any]]:
        """
        Check if a signal passes all risk rules.
        Returns (passed, details).
        """
        details = {"checks": [], "warnings": [], "rejections": []}

        async with get_db_session() as session:
            # Get active risk rules
            result = await session.execute(
                select(RiskRule).where(RiskRule.is_active == True).order_by(RiskRule.priority)
            )
            rules = result.scalars().all()

            # Get account (from signal context or default)
            account = await self._get_signal_account(signal, session)
            if not account:
                return False, {"reason": "No account found", "checks": []}

            for rule in rules:
                # Check if rule applies to this signal
                if not self._rule_applies(rule, signal, account):
                    continue

                passed, check_details = await self._evaluate_rule(rule, signal, account, session)

                check_record = RiskCheck(
                    rule_id=rule.id,
                    account_id=account.id,
                    strategy_id=signal.strategy_id,
                    agent_id=signal.agent_id,
                    signal_id=signal.id,
                    current_value=check_details.get("current_value"),
                    threshold_value=check_details.get("threshold_value"),
                    result=RiskCheckResult.PASSED.value if passed else RiskCheckResult.REJECTED.value,
                    action_taken=rule.violation_action.value if not passed else None,
                    details=check_details,
                )
                session.add(check_record)

                details["checks"].append({
                    "rule_id": rule.id,
                    "rule_name": rule.name,
                    "passed": passed,
                    "details": check_details,
                })

                if not passed:
                    rejection_record = {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "signal_id": signal.id,
                        "symbol": signal.symbol,
                        "rule": rule.name,
                        "action": rule.violation_action.value,
                        "details": check_details,
                    }
                    self.rejection_history.append(rejection_record)
                    if len(self.rejection_history) > self.max_rejection_history:
                        self.rejection_history.pop(0)

                    details["rejections"].append({
                        "rule": rule.name,
                        "action": rule.violation_action.value,
                        "details": check_details,
                    })

                    # Record violation
                    violation = RiskViolation(
                        rule_id=rule.id,
                        check_id=check_record.id,
                        account_id=account.id,
                        strategy_id=signal.strategy_id,
                        agent_id=signal.agent_id,
                        severity="high" if rule.violation_action in [
                            RiskViolationAction.CLOSE_ALL_POSITIONS,
                            RiskViolationAction.HALT_ACCOUNT,
                            RiskViolationAction.KILL_SWITCH,
                        ] else "medium",
                        current_value=check_details.get("current_value", 0),
                        threshold_value=check_details.get("threshold_value", 0),
                        excess_pct=check_details.get("excess_pct", 0),
                        action_taken=rule.violation_action.value,
                        action_details=check_details,
                    )
                    session.add(violation)

                    # Execute action
                    await self._execute_risk_action(rule.violation_action, account, signal, session)

                    if rule.is_blocking:
                        await session.flush()
                        return False, details

                elif check_details.get("warning"):
                    details["warnings"].append({
                        "rule": rule.name,
                        "details": check_details,
                    })

            await session.flush()
            return len(details["rejections"]) == 0, details

    def _rule_applies(self, rule: RiskRule, signal: Signal, account: VirtualAccount) -> bool:
        """Check if a risk rule applies to this signal/account."""
        if rule.scope == RiskRuleScope.GLOBAL:
            return True
        elif rule.scope == RiskRuleScope.ACCOUNT:
            return rule.scope_id == account.id
        elif rule.scope == RiskRuleScope.STRATEGY:
            return rule.scope_id == signal.strategy_id
        elif rule.scope == RiskRuleScope.AGENT:
            return rule.scope_id == signal.agent_id
        elif rule.scope == RiskRuleScope.INSTRUMENT:
            return rule.scope_id == signal.instrument_id
        return False

    async def _evaluate_rule(
        self,
        rule: RiskRule,
        signal: Signal,
        account: VirtualAccount,
        session: AsyncSession,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Evaluate a specific risk rule."""
        params = rule.parameters
        threshold = rule.threshold_value
        operator = rule.threshold_operator
        details = {}

        if rule.rule_type == RiskRuleType.MAX_DAILY_LOSS:
            return await self._check_daily_loss(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_DRAWDOWN:
            return await self._check_drawdown(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_RISK_PER_TRADE:
            return await self._check_risk_per_trade(signal, threshold, params)

        elif rule.rule_type == RiskRuleType.MAX_PORTFOLIO_EXPOSURE:
            return await self._check_portfolio_exposure(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_LEVERAGE:
            return await self._check_leverage(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_CONSECUTIVE_LOSSES:
            return await self._check_consecutive_losses(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_CORRELATED_POSITIONS:
            return await self._check_correlated_positions(account, signal, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_POSITION_SIZE:
            return await self._check_position_size(signal, account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MAX_DAILY_TRADES:
            return await self._check_daily_trades(account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.TRADING_HOURS:
            return await self._check_trading_hours(signal, params)

        elif rule.rule_type == RiskRuleType.INSTRUMENT_RESTRICTION:
            return await self._check_instrument_restriction(signal, params, session)

        elif rule.rule_type == RiskRuleType.VOLATILITY_LIMIT:
            return await self._check_volatility_limit(signal, account, threshold, params, session)

        elif rule.rule_type == RiskRuleType.LIQUIDITY_LIMIT:
            return await self._check_liquidity_limit(signal, threshold, params, session)

        elif rule.rule_type == RiskRuleType.MARGIN_LEVEL:
            return await self._check_margin_level(account, threshold, params)

        elif rule.rule_type == RiskRuleType.CUSTOM:
            return await self._check_custom_rule(rule, signal, account, session)

        return True, {"reason": "Rule type not implemented"}

    async def _check_daily_loss(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check daily loss limit."""
        today = date.today()
        threshold = threshold or self._get_config_value("max_daily_loss_pct", 2.0)

        result = await session.execute(
            select(func.sum(Trade.pnl)).where(
                and_(
                    Trade.account_id == account.id,
                    func.date(Trade.executed_at) == today,
                )
            )
        )
        daily_pnl = result.scalar() or Decimal("0")

        if daily_pnl < 0:
            loss_pct = abs(float(daily_pnl)) / float(account.current_balance) * 100
            details = {
                "current_value": loss_pct,
                "threshold_value": threshold,
                "daily_pnl": float(daily_pnl),
                "account_balance": float(account.current_balance),
                "excess_pct": max(0, loss_pct - threshold) / threshold * 100 if threshold > 0 else 0,
            }
            passed = loss_pct < threshold
            details["warning"] = loss_pct >= threshold * 0.8
            return passed, details

        return True, {"current_value": 0, "threshold_value": threshold}

    async def _check_drawdown(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check max drawdown."""
        threshold = threshold or self._get_config_value("max_drawdown_pct", 10.0)

        if account.peak_equity > 0:
            dd_pct = float(account.current_drawdown) / float(account.peak_equity) * 100
        else:
            dd_pct = 0

        details = {
            "current_value": dd_pct,
            "threshold_value": threshold,
            "current_drawdown": float(account.current_drawdown),
            "peak_equity": float(account.peak_equity),
            "excess_pct": max(0, dd_pct - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = dd_pct < threshold
        details["warning"] = dd_pct >= threshold * 0.8
        return passed, details

    async def _check_risk_per_trade(
        self, signal: Signal, threshold: Optional[float], params: Dict
    ) -> Tuple[bool, Dict]:
        """Check risk per trade."""
        threshold = threshold or self._get_config_value("max_risk_per_trade_pct", 1.0)

        if signal.suggested_risk_pct:
            risk_pct = signal.suggested_risk_pct
        elif signal.stop_loss and signal.price:
            risk_pct = abs(float(signal.price) - float(signal.stop_loss)) / float(signal.price) * 100
        else:
            risk_pct = 0

        details = {
            "current_value": risk_pct,
            "threshold_value": threshold,
            "excess_pct": max(0, risk_pct - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = risk_pct <= threshold
        details["warning"] = risk_pct >= threshold * 0.8
        return passed, details

    async def _check_portfolio_exposure(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check portfolio exposure."""
        threshold = threshold or self._get_config_value("max_portfolio_exposure_pct", 80.0)

        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        total_exposure = sum(
            float(p.quantity) * float(p.current_price) for p in positions
        )

        exposure_pct = total_exposure / float(account.equity) * 100 if account.equity > 0 else 0

        details = {
            "current_value": exposure_pct,
            "threshold_value": threshold,
            "total_exposure": total_exposure,
            "account_equity": float(account.equity),
            "open_positions": len(positions),
            "excess_pct": max(0, exposure_pct - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = exposure_pct < threshold
        details["warning"] = exposure_pct >= threshold * 0.8
        return passed, details

    async def _check_leverage(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check leverage."""
        threshold = threshold or self._get_config_value("max_leverage", 10.0)

        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        max_lev = 0
        for pos in positions:
            if pos.margin_used > 0:
                lev = float(pos.quantity) * float(pos.current_price) / float(pos.margin_used)
                max_lev = max(max_lev, lev)

        details = {
            "current_value": max_lev,
            "threshold_value": threshold,
            "excess_pct": max(0, max_lev - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = max_lev <= threshold
        details["warning"] = max_lev >= threshold * 0.8
        return passed, details

    async def _check_consecutive_losses(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check consecutive losses."""
        threshold = int(threshold or self._get_config_value("max_consecutive_losses", 5))

        result = await session.execute(
            select(Trade).where(
                and_(
                    Trade.account_id == account.id,
                )
            ).order_by(Trade.executed_at.desc()).limit(threshold + 5)
        )
        trades = result.scalars().all()

        consecutive = 0
        for trade in trades:
            if float(trade.pnl) < 0:
                consecutive += 1
            else:
                break

        details = {
            "current_value": consecutive,
            "threshold_value": threshold,
            "excess_pct": max(0, consecutive - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = consecutive < threshold
        details["warning"] = consecutive >= threshold - 1
        return passed, details

    async def _check_correlated_positions(
        self, account: VirtualAccount, signal: Signal, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check correlated positions."""
        # Simplified - would use actual correlation matrix
        threshold = int(threshold or self._get_config_value("max_correlated_positions", 3))
        corr_threshold = params.get("correlation_threshold", 0.7)

        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        # Count positions in same asset class
        signal_instrument = await session.get(Instrument, signal.instrument_id)
        same_class = sum(1 for p in positions if p.instrument.asset_class == signal_instrument.asset_class)

        details = {
            "current_value": same_class,
            "threshold_value": threshold,
            "asset_class": signal_instrument.asset_class.value if signal_instrument else "unknown",
            "excess_pct": max(0, same_class - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = same_class < threshold
        details["warning"] = same_class >= threshold - 1
        return passed, details

    async def _check_position_size(
        self, signal: Signal, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check position size."""
        threshold = threshold or self._get_config_value("max_position_size_pct", 10.0)

        if signal.suggested_quantity and signal.price:
            position_value = float(signal.suggested_quantity) * float(signal.price)
            size_pct = position_value / float(account.equity) * 100 if account.equity > 0 else 0
        else:
            size_pct = 0

        details = {
            "current_value": size_pct,
            "threshold_value": threshold,
            "excess_pct": max(0, size_pct - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = size_pct <= threshold
        details["warning"] = size_pct >= threshold * 0.8
        return passed, details

    async def _check_daily_trades(
        self, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check daily trade count."""
        today = date.today()
        threshold = int(threshold or self._get_config_value("max_daily_trades", 50))

        result = await session.execute(
            select(func.count(Trade.id)).where(
                and_(
                    Trade.account_id == account.id,
                    func.date(Trade.executed_at) == today,
                )
            )
        )
        count = result.scalar() or 0

        details = {
            "current_value": count,
            "threshold_value": threshold,
            "excess_pct": max(0, count - threshold) / threshold * 100 if threshold > 0 else 0,
        }
        passed = count < threshold
        details["warning"] = count >= threshold * 0.8
        return passed, details

    async def _check_trading_hours(self, signal: Signal, params: Dict) -> Tuple[bool, Dict]:
        """Check if trading is allowed at current time."""
        # Simplified - would check instrument trading sessions
        return True, {"current_value": 1, "threshold_value": 1}

    async def _check_instrument_restriction(self, signal: Signal, params: Dict, session: AsyncSession) -> Tuple[bool, Dict]:
        """Check if instrument is restricted."""
        restricted = params.get("restricted_symbols", [])
        allowed = params.get("allowed_symbols", [])

        if restricted and signal.symbol in restricted:
            return False, {"reason": f"Symbol {signal.symbol} is restricted"}

        if allowed and signal.symbol not in allowed:
            return False, {"reason": f"Symbol {signal.symbol} not in allowed list"}

        return True, {"current_value": 1, "threshold_value": 1}

    async def _check_volatility_limit(
        self, signal: Signal, account: VirtualAccount, threshold: Optional[float],
        params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check volatility limit."""
        # Would check ATR or other volatility measure
        return True, {"current_value": 1, "threshold_value": 1}

    async def _check_liquidity_limit(
        self, signal: Signal, threshold: Optional[float], params: Dict, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Check liquidity."""
        # Would check volume, spread, order book depth
        return True, {"current_value": 1, "threshold_value": 1}

    async def _check_margin_level(
        self, account: VirtualAccount, threshold: Optional[float], params: Dict
    ) -> Tuple[bool, Dict]:
        """Check margin level."""
        if account.used_margin > 0:
            margin_level = float(account.equity) / float(account.used_margin) * 100
        else:
            margin_level = 999

        margin_call = params.get("margin_call_level", 100)
        stop_out = params.get("stop_out_level", 50)

        details = {
            "current_value": margin_level,
            "threshold_value": margin_call,
            "margin_call_level": margin_call,
            "stop_out_level": stop_out,
        }

        if margin_level <= stop_out:
            return False, {**details, "reason": "Stop out level reached"}
        elif margin_level <= margin_call:
            return True, {**details, "warning": True, "reason": "Margin call"}
        return True, details

    async def _check_custom_rule(
        self, rule: RiskRule, signal: Signal, account: VirtualAccount, session: AsyncSession
    ) -> Tuple[bool, Dict]:
        """Evaluate custom rule (would use expression evaluator)."""
        return True, {"reason": "Custom rule not implemented"}

    def _get_config_value(self, key: str, default: Any) -> Any:
        """Get config value from cache or default."""
        return self.risk_cache.get(key, default)

    async def _get_signal_account(self, signal: Signal, session: AsyncSession) -> Optional[VirtualAccount]:
        """Get account for signal."""
        # In real implementation, would get from signal context
        result = await session.execute(
            select(VirtualAccount).where(VirtualAccount.status == "active").limit(1)
        )
        return result.scalar_one_or_none()

    async def _execute_risk_action(
        self,
        action: RiskViolationAction,
        account: VirtualAccount,
        signal: Signal,
        session: AsyncSession,
    ):
        """Execute risk violation action."""
        if action == RiskViolationAction.LOG:
            pass  # Already logged

        elif action == RiskViolationAction.WARN:
            await self._log_warning(account, signal, "Risk warning triggered")

        elif action == RiskViolationAction.REJECT_ORDER:
            pass  # Signal rejected by returning False

        elif action == RiskViolationAction.REDUCE_POSITION:
            await self._reduce_positions(account, session)

        elif action == RiskViolationAction.CLOSE_POSITION:
            await self._close_signal_position(signal, account, session)

        elif action == RiskViolationAction.CLOSE_ALL_POSITIONS:
            await self._close_all_positions(account, session)

        elif action == RiskViolationAction.HALT_STRATEGY:
            await self._halt_strategy(signal.strategy_id, session)

        elif action == RiskViolationAction.HALT_AGENT:
            await self._halt_agent(signal.agent_id)

        elif action == RiskViolationAction.HALT_ACCOUNT:
            await self._halt_account(account.id, session)

        elif action == RiskViolationAction.KILL_SWITCH:
            await self._activate_kill_switch(f"Risk rule triggered: {signal.symbol}")

    async def _reduce_positions(self, account: VirtualAccount, session: AsyncSession):
        """Reduce positions by 50%."""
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
            reduce_qty = pos.quantity / 2
            if reduce_qty > 0:
                # Create reducing order
                close_order = Order(
                    account_id=account.id,
                    instrument_id=pos.instrument_id,
                    symbol=pos.symbol,
                    side="sell" if pos.side == "long" else "buy",
                    order_type="market",
                    status="pending",
                    quantity=reduce_qty,
                )
                session.add(close_order)

    async def _close_signal_position(self, signal: Signal, account: VirtualAccount, session: AsyncSession):
        """Close position related to signal."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.instrument_id == signal.instrument_id,
                    Position.closed_at == None,
                )
            )
        )
        position = result.scalar_one_or_none()

        if position:
            close_order = Order(
                account_id=account.id,
                instrument_id=position.instrument_id,
                symbol=position.symbol,
                side="sell" if position.side == "long" else "buy",
                order_type="market",
                status="pending",
                quantity=position.quantity,
            )
            session.add(close_order)

    async def _close_all_positions(self, account: VirtualAccount, session: AsyncSession):
        """Close all positions for account."""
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
            close_order = Order(
                account_id=account.id,
                instrument_id=pos.instrument_id,
                symbol=pos.symbol,
                side="sell" if pos.side == "long" else "buy",
                order_type="market",
                status="pending",
                quantity=pos.quantity,
            )
            session.add(close_order)

    async def _halt_strategy(self, strategy_id: int, session: AsyncSession):
        """Halt a strategy."""
        result = await session.execute(
            select(Strategy).where(Strategy.id == strategy_id)
        )
        strategy = result.scalar_one_or_none()
        if strategy:
            strategy.status = "paused"

    async def _halt_agent(self, agent_id: int):
        """Halt an agent."""
        if agent_id:
            agent = agent_manager.get_agent(f"AGENT_{agent_id:02d}")
            if agent:
                await agent.pause()

    async def _halt_account(self, account_id: int, session: AsyncSession):
        """Halt an account."""
        result = await session.execute(
            select(VirtualAccount).where(VirtualAccount.id == account_id)
        )
        account = result.scalar_one_or_none()
        if account:
            account.status = "suspended"

    async def _activate_kill_switch(self, reason: str):
        """Activate emergency kill switch."""
        self.kill_switch_active = True

        async with get_db_session() as session:
            result = await session.execute(
                select(KillSwitch).where(KillSwitch.name == "main")
            )
            ks = result.scalar_one_or_none()

            if not ks:
                ks = KillSwitch(
                    name="main",
                    status=KillSwitchStatus.ACTIVE,
                    triggers=[],
                    actions=["close_all_positions", "halt_all_agents"],
                    triggered_at=datetime.now(timezone.utc),
                    triggered_by="risk_engine",
                    trigger_reason=reason,
                    requires_manual_reset=True,
                )
                session.add(ks)
            else:
                ks.status = KillSwitchStatus.ACTIVE
                ks.triggered_at = datetime.now(timezone.utc)
                ks.trigger_reason = reason

            # Close all positions across all accounts
            result = await session.execute(
                select(VirtualAccount).where(VirtualAccount.status == "active")
            )
            accounts = result.scalars().all()

            for account in accounts:
                await self._close_all_positions(account, session)
                account.status = "suspended"

            await session.flush()

    async def _check_kill_switch(self):
        """Check if kill switch should be triggered."""
        # Check kill switch conditions
        async with get_db_session() as session:
            result = await session.execute(
                select(KillSwitch).where(KillSwitch.status == KillSwitchStatus.ARMED)
            )
            kill_switches = result.scalars().all()

            for ks in kill_switches:
                for trigger in ks.triggers:
                    if await self._evaluate_kill_switch_trigger(trigger, session):
                        ks.status = KillSwitchStatus.TRIGGERED
                        ks.triggered_at = datetime.now(timezone.utc)
                        ks.trigger_reason = f"Trigger condition met: {trigger}"
                        await self._activate_kill_switch(ks.trigger_reason)
                        break

    async def _evaluate_kill_switch_trigger(self, trigger: Dict, session: AsyncSession) -> bool:
        """Evaluate kill switch trigger condition."""
        # Simplified - would evaluate complex conditions
        return False

    async def _update_portfolio_snapshots(self):
        """Update portfolio snapshots for all active accounts."""
        async with get_db_session() as session:
            result = await session.execute(
                select(VirtualAccount).where(VirtualAccount.status == "active")
            )
            accounts = result.scalars().all()

            for account in accounts:
                await self._create_portfolio_snapshot(account, session)

    async def _create_portfolio_snapshot(self, account: VirtualAccount, session: AsyncSession):
        """Create portfolio snapshot."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                    Position.closed_at == None,
                )
            )
        )
        positions = result.scalars().all()

        # Exposure by asset class
        exposure_by_class = {}
        exposure_by_currency = {}
        exposure_by_symbol = {}

        for pos in positions:
            instrument = await session.get(Instrument, pos.instrument_id)
            if instrument:
                value = float(pos.quantity) * float(pos.current_price)

                # By asset class
                asset_class = instrument.asset_class.value
                exposure_by_class[asset_class] = exposure_by_class.get(asset_class, 0) + value

                # By currency
                currency = instrument.currency
                exposure_by_currency[currency] = exposure_by_currency.get(currency, 0) + value

                # By symbol
                exposure_by_symbol[pos.symbol] = exposure_by_symbol.get(pos.symbol, 0) + value

        # Calculate correlations (simplified)
        correlated_groups = []

        snapshot = PortfolioSnapshot(
            account_id=account.id,
            timestamp=datetime.now(timezone.utc),
            balance=account.current_balance,
            equity=account.equity,
            free_margin=account.free_margin,
            used_margin=account.used_margin,
            margin_level=float(account.equity) / float(account.used_margin) * 100 if account.used_margin > 0 else None,
            open_positions=len(positions),
            long_positions=sum(1 for p in positions if p.side == "long"),
            short_positions=sum(1 for p in positions if p.side == "short"),
            total_volume=sum(Decimal(str(p.quantity)) for p in positions),
            exposure_by_asset_class=exposure_by_class,
            exposure_by_currency=exposure_by_currency,
            exposure_by_symbol=exposure_by_symbol,
            current_drawdown=account.current_drawdown,
            max_drawdown=account.max_drawdown,
            daily_pnl=account.current_balance - account.initial_balance,  # Simplified
            unrealized_pnl=sum(p.unrealized_pnl for p in positions),
            realized_pnl=sum(p.realized_pnl for p in positions),
            correlated_groups=correlated_groups,
        )
        session.add(snapshot)

    async def _log_warning(self, account: VirtualAccount, signal: Signal, message: str):
        """Log risk warning."""
        async with get_db_session() as session:
            audit = AuditLog(
                event_type=AuditEventType.RISK_VIOLATION.value,
                event_id=str(uuid.uuid4()),
                actor_type="risk_engine",
                actor_id="risk_manager",
                account_id=account.id,
                strategy_id=signal.strategy_id,
                agent_id=signal.agent_id,
                instrument_id=signal.instrument_id,
                symbol=signal.symbol,
                action="risk_warning",
                description=message,
                success=True,
            )
            session.add(audit)

    async def reset_kill_switch(self, reset_by: str = "manual"):
        """Reset kill switch after manual review."""
        async with get_db_session() as session:
            result = await session.execute(
                select(KillSwitch).where(KillSwitch.name == "main")
            )
            ks = result.scalar_one_or_none()
            if ks:
                ks.status = KillSwitchStatus.INACTIVE
                ks.reset_at = datetime.now(timezone.utc)
                ks.reset_by = reset_by
                await session.commit()
        self.kill_switch_active = False
        self.circuit_breaker_count = 0
        self.circuit_breaker_reset_time = None
        await self._log_info("Kill switch reset manually", reset_by=reset_by)

    async def _log_info(self, message: str, **kwargs):
        """Log info message."""
        async with get_db_session() as session:
            audit = AuditLog(
                event_type=AuditEventType.SYSTEM_START.value,
                event_id=str(uuid.uuid4()),
                actor_type="risk_engine",
                actor_id="risk_manager",
                action="info",
                description=message,
                success=True,
                metadata=kwargs,
            )
            session.add(audit)

    def get_risk_status(self) -> Dict[str, Any]:
        """Get current risk engine status."""
        return {
            "kill_switch_active": self.kill_switch_active,
            "circuit_breaker_active": self._is_circuit_breaker_active(),
            "circuit_breaker_count": self.circuit_breaker_count,
            "circuit_breaker_threshold": self.circuit_breaker_threshold,
            "circuit_breaker_reset_time": self.circuit_breaker_reset_time.isoformat() if self.circuit_breaker_reset_time else None,
            "recent_rejections": self.rejection_history[-10:] if self.rejection_history else [],
            "total_rejections": len(self.rejection_history),
        }


# Global risk engine
risk_engine = RiskEngine()