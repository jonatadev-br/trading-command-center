"""Risk management and audit models."""

import enum
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any
from sqlalchemy import (
    String,
    Integer,
    Numeric,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    UniqueConstraint,
    Text,
    Boolean,
    JSON,
    CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from app.core.database import Base


class RiskRuleType(str, enum.Enum):
    """Risk rule type enumeration."""
    MAX_DAILY_LOSS = "max_daily_loss"
    MAX_DRAWDOWN = "max_drawdown"
    MAX_RISK_PER_TRADE = "max_risk_per_trade"
    MAX_PORTFOLIO_EXPOSURE = "max_portfolio_exposure"
    MAX_LEVERAGE = "max_leverage"
    MAX_CONSECUTIVE_LOSSES = "max_consecutive_losses"
    MAX_CORRELATED_POSITIONS = "max_correlated_positions"
    MAX_POSITION_SIZE = "max_position_size"
    MAX_DAILY_TRADES = "max_daily_trades"
    TRADING_HOURS = "trading_hours"
    INSTRUMENT_RESTRICTION = "instrument_restriction"
    VOLATILITY_LIMIT = "volatility_limit"
    LIQUIDITY_LIMIT = "liquidity_limit"
    MARGIN_LEVEL = "margin_level"
    CUSTOM = "custom"


class RiskRuleScope(str, enum.Enum):
    """Risk rule scope enumeration."""
    GLOBAL = "global"
    ACCOUNT = "account"
    STRATEGY = "strategy"
    AGENT = "agent"
    INSTRUMENT = "instrument"
    ASSET_CLASS = "asset_class"


class RiskViolationAction(str, enum.Enum):
    """Risk violation action enumeration."""
    LOG = "log"
    WARN = "warn"
    REJECT_ORDER = "reject_order"
    REDUCE_POSITION = "reduce_position"
    CLOSE_POSITION = "close_position"
    CLOSE_ALL_POSITIONS = "close_all_positions"
    HALT_STRATEGY = "halt_strategy"
    HALT_AGENT = "halt_agent"
    HALT_ACCOUNT = "halt_account"
    KILL_SWITCH = "kill_switch"


class RiskCheckResult(str, enum.Enum):
    """Risk check result enumeration."""
    PASSED = "passed"
    WARNING = "warning"
    REJECTED = "rejected"
    ERROR = "error"


class AuditEventType(str, enum.Enum):
    """Audit event type enumeration."""
    SYSTEM_START = "system_start"
    SYSTEM_STOP = "system_stop"
    AGENT_START = "agent_start"
    AGENT_STOP = "agent_stop"
    AGENT_ERROR = "agent_error"
    SIGNAL_GENERATED = "signal_generated"
    SIGNAL_VALIDATED = "signal_validated"
    SIGNAL_REJECTED = "signal_rejected"
    ORDER_SUBMITTED = "order_submitted"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELLED = "order_cancelled"
    ORDER_REJECTED = "order_rejected"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"
    POSITION_MODIFIED = "position_modified"
    RISK_CHECK = "risk_check"
    RISK_VIOLATION = "risk_violation"
    RISK_ACTION = "risk_action"
    KILL_SWITCH_ACTIVATED = "kill_switch_activated"
    BACKTEST_STARTED = "backtest_started"
    BACKTEST_COMPLETED = "backtest_completed"
    STRATEGY_CREATED = "strategy_created"
    STRATEGY_UPDATED = "strategy_updated"
    STRATEGY_ACTIVATED = "strategy_activated"
    CONFIG_CHANGED = "config_changed"
    DATA_IMPORTED = "data_imported"
    USER_ACTION = "user_action"
    ERROR = "error"


class KillSwitchStatus(str, enum.Enum):
    """Kill switch status."""
    INACTIVE = "inactive"
    ARMED = "armed"
    ACTIVE = "active"
    TRIGGERED = "triggered"


class RiskRule(Base):
    """Risk management rule."""

    __tablename__ = "risk_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Rule classification
    rule_type: Mapped[RiskRuleType] = mapped_column(Enum(RiskRuleType), nullable=False, index=True)
    scope: Mapped[RiskRuleScope] = mapped_column(Enum(RiskRuleScope), default=RiskRuleScope.GLOBAL, nullable=False)
    scope_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)  # Account/Strategy/Agent ID

    # Rule parameters (JSON)
    parameters: Mapped[Dict[str, Any]] = mapped_column(SQLiteJSON, nullable=False, default=dict)
    threshold_value: Mapped[Optional[float]] = mapped_column(nullable=True)
    threshold_operator: Mapped[str] = mapped_column(String(10), default=">=")  # >=, >, <=, <, ==, !=

    # Violation handling
    violation_action: Mapped[RiskViolationAction] = mapped_column(Enum(RiskViolationAction), default=RiskViolationAction.REJECT_ORDER, nullable=False)
    warning_threshold_pct: Mapped[Optional[float]] = mapped_column(nullable=True)  # Percentage of threshold for warning
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=300)  # Cooldown after violation

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_blocking: Mapped[bool] = mapped_column(Boolean, default=True)  # If false, only logs warning
    priority: Mapped[int] = mapped_column(Integer, default=100)  # Lower = higher priority

    # Metadata
    created_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    trigger_count: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index("ix_risk_rule_scope", "scope", "scope_id"),
        Index("ix_risk_rule_active_type", "is_active", "rule_type"),
    )

    def __repr__(self) -> str:
        return f"<RiskRule(name={self.name}, type={self.rule_type.value}, active={self.is_active})>"


class RiskCheck(Base):
    """Risk check execution log."""

    __tablename__ = "risk_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(Integer, ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False, index=True)

    # Context
    account_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("virtual_accounts.id", ondelete="SET NULL"), nullable=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)
    order_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)

    # Check details
    current_value: Mapped[Optional[float]] = mapped_column(nullable=True)
    threshold_value: Mapped[Optional[float]] = mapped_column(nullable=True)
    result: Mapped[str] = mapped_column(String(20), nullable=False)  # RiskCheckResult
    action_taken: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # RiskViolationAction

    # Details
    details: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timing
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    execution_time_ms: Mapped[Optional[float]] = mapped_column(nullable=True)

    __table_args__ = (
        Index("ix_risk_check_account_time", "account_id", "checked_at"),
        Index("ix_risk_check_result", "result"),
    )

    def __repr__(self) -> str:
        return f"<RiskCheck(rule={self.rule_id}, result={self.result}, value={self.current_value})>"


class RiskViolation(Base):
    """Risk violation record."""

    __tablename__ = "risk_violations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(Integer, ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False, index=True)
    check_id: Mapped[int] = mapped_column(Integer, ForeignKey("risk_checks.id", ondelete="CASCADE"), nullable=False)

    # Context
    account_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("virtual_accounts.id", ondelete="SET NULL"), nullable=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)

    # Violation details
    severity: Mapped[str] = mapped_column(String(20), default="medium")  # low, medium, high, critical
    current_value: Mapped[float] = mapped_column(nullable=False)
    threshold_value: Mapped[float] = mapped_column(nullable=False)
    excess_pct: Mapped[float] = mapped_column(default=0.0)

    # Action
    action_taken: Mapped[str] = mapped_column(String(50), nullable=False)  # RiskViolationAction
    action_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    action_success: Mapped[bool] = mapped_column(Boolean, default=False)
    action_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Resolution
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    __table_args__ = (
        Index("ix_risk_violation_account_time", "account_id", "created_at"),
        Index("ix_risk_violation_resolved", "is_resolved"),
    )

    def __repr__(self) -> str:
        return f"<RiskViolation(rule={self.rule_id}, severity={self.severity}, action={self.action_taken})>"


class KillSwitch(Base):
    """Emergency kill switch."""

    __tablename__ = "kill_switch"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), default="main", nullable=False)

    # Status
    status: Mapped[KillSwitchStatus] = mapped_column(Enum(KillSwitchStatus), default=KillSwitchStatus.INACTIVE, nullable=False)

    # Triggers (JSON array of conditions)
    triggers: Mapped[List[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=False, default=list)

    # Scope
    scope: Mapped[RiskRuleScope] = mapped_column(Enum(RiskRuleScope), default=RiskRuleScope.GLOBAL)
    scope_ids: Mapped[Optional[List[int]]] = mapped_column(SQLiteJSON, nullable=True)

    # Actions when triggered
    actions: Mapped[List[str]] = mapped_column(SQLiteJSON, nullable=False, default=list)  # RiskViolationAction values

    # State
    triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    triggered_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    trigger_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    trigger_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Recovery
    requires_manual_reset: Mapped[bool] = mapped_column(Boolean, default=True)
    reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reset_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Metadata
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<KillSwitch(name={self.name}, status={self.status.value})>"


class AuditLog(Base):
    """Comprehensive audit log for all system events."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # Event identification
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # AuditEventType
    event_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)  # UUID
    correlation_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)  # For tracing related events

    # Actor
    actor_type: Mapped[str] = mapped_column(String(50), nullable=False)  # system, agent, user, strategy, risk_engine
    actor_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    actor_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    # Context
    account_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("virtual_accounts.id", ondelete="SET NULL"), nullable=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    instrument_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("instruments.id", ondelete="SET NULL"), nullable=True)
    symbol: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)

    # Event data
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    before_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    after_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Result
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Security
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Timing
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    duration_ms: Mapped[Optional[float]] = mapped_column(nullable=True)

    __table_args__ = (
        Index("ix_audit_actor_time", "actor_type", "actor_id", "timestamp"),
        Index("ix_audit_account_time", "account_id", "timestamp"),
        Index("ix_audit_correlation", "correlation_id"),
        Index("ix_audit_event_type_time", "event_type", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<AuditLog(event={self.event_type}, actor={self.actor_type}, success={self.success})>"


class PortfolioSnapshot(Base):
    """Portfolio snapshot for risk monitoring and reporting."""

    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id", ondelete="CASCADE"), nullable=False, index=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    # Account metrics
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    equity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    free_margin: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    used_margin: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    margin_level: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Position metrics
    open_positions: Mapped[int] = mapped_column(Integer, default=0)
    long_positions: Mapped[int] = mapped_column(Integer, default=0)
    short_positions: Mapped[int] = mapped_column(Integer, default=0)
    total_volume: Mapped[Decimal] = mapped_column(Numeric(24, 8), default=Decimal("0"))

    # Exposure by asset class
    exposure_by_asset_class: Mapped[Optional[Dict[str, float]]] = mapped_column(SQLiteJSON, nullable=True)
    exposure_by_currency: Mapped[Optional[Dict[str, float]]] = mapped_column(SQLiteJSON, nullable=True)
    exposure_by_symbol: Mapped[Optional[Dict[str, float]]] = mapped_column(SQLiteJSON, nullable=True)

    # Risk metrics
    current_drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    max_drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    daily_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    daily_pnl_pct: Mapped[float] = mapped_column(default=0.0)
    unrealized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Correlation
    max_correlation: Mapped[Optional[float]] = mapped_column(nullable=True)
    correlated_groups: Mapped[Optional[List[List[str]]]] = mapped_column(SQLiteJSON, nullable=True)

    # VaR (Value at Risk)
    var_95: Mapped[Optional[float]] = mapped_column(nullable=True)
    var_99: Mapped[Optional[float]] = mapped_column(nullable=True)
    expected_shortfall: Mapped[Optional[float]] = mapped_column(nullable=True)

    __table_args__ = (
        UniqueConstraint("account_id", "timestamp", name="uq_portfolio_snapshot_account_time"),
        Index("ix_portfolio_snapshot_account_time", "account_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<PortfolioSnapshot(account={self.account_id}, equity={self.equity}, dd={self.current_drawdown})>"