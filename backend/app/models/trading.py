"""Trading models - orders, positions, trades, strategies, agents."""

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
from app.models.market import StrategyStatus, AssetClass, AgentStatus


class AccountType(str, enum.Enum):
    """Account type enumeration."""
    REAL = "real"
    PAPER = "paper"
    BACKTEST = "backtest"


class AccountStatus(str, enum.Enum):
    """Account status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class TradeDirection(str, enum.Enum):
    """Trade direction for reporting."""
    LONG = "long"
    SHORT = "short"


class StrategyType(str, enum.Enum):
    """Strategy type classification."""
    TREND_FOLLOWING = "trend_following"
    MEAN_REVERSION = "mean_reversion"
    BREAKOUT = "breakout"
    MOMENTUM = "momentum"
    ARBITRAGE = "arbitrage"
    SCALPING = "scalping"
    SWING = "swing"
    POSITION = "position"
    ALGORITHMIC = "algorithmic"
    ML_BASED = "ml_based"
    MANUAL = "manual"
    HYBRID = "hybrid"


class BacktestStatus(str, enum.Enum):
    """Backtest status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class OptimizationStatus(str, enum.Enum):
    """Optimization status enumeration."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class VirtualAccount(Base):
    """Virtual/paper trading account."""

    __tablename__ = "virtual_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    account_type: Mapped[AccountType] = mapped_column(Enum(AccountType), default=AccountType.PAPER, nullable=False)
    status: Mapped[AccountStatus] = mapped_column(Enum(AccountStatus), default=AccountStatus.ACTIVE, nullable=False)

    # Balance
    initial_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    current_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    equity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    free_margin: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    used_margin: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Risk limits
    max_daily_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    max_drawdown_pct: Mapped[Optional[float]] = mapped_column(nullable=True)
    max_positions: Mapped[int] = mapped_column(Integer, default=20)
    max_leverage: Mapped[float] = mapped_column(default=10.0)

    # Performance tracking
    total_trades: Mapped[int] = mapped_column(Integer, default=0)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0)
    losing_trades: Mapped[int] = mapped_column(Integer, default=0)
    total_profit: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    total_loss: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    max_drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    peak_equity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    current_drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Settings
    auto_close_on_risk: Mapped[bool] = mapped_column(Boolean, default=True)
    simulate_latency_ms: Mapped[int] = mapped_column(Integer, default=50)
    simulate_slippage: Mapped[bool] = mapped_column(Boolean, default=True)

    # Metadata
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    settings_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    orders: Mapped[List["Order"]] = relationship("Order", back_populates="account", lazy="dynamic")
    positions: Mapped[List["Position"]] = relationship("Position", back_populates="account", lazy="dynamic")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="account", lazy="dynamic")
    equity_curve: Mapped[List["EquityCurvePoint"]] = relationship("EquityCurvePoint", back_populates="account", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<VirtualAccount(name={self.name}, type={self.account_type.value}, balance={self.current_balance})>"


class Order(Base):
    """Order model for paper trading and backtesting."""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("virtual_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    instrument_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    # Order identification
    client_order_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)
    broker_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Order details
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # OrderSide
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)  # OrderType
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)  # OrderStatus

    # Quantities and prices
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    filled_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    remaining_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)

    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)  # Limit/Stop price
    stop_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)  # Stop price for stop-limit
    trailing_distance: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    average_fill_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # Risk management
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    take_profit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # Time
    time_in_force: Mapped[str] = mapped_column(String(20), default="GTC")  # GTC, IOC, FOK, GTD
    expire_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Execution
    filled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Costs
    commission: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    swap: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))

    # Strategy/Agent linkage
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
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

    # Relationships
    account: Mapped["VirtualAccount"] = relationship("VirtualAccount", back_populates="orders")
    instrument: Mapped["Instrument"] = relationship("Instrument", lazy="joined")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="order", lazy="dynamic")

    __table_args__ = (
        Index("ix_order_account_status", "account_id", "status"),
        Index("ix_order_symbol_status", "symbol", "status"),
        Index("ix_order_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Order(id={self.id}, symbol={self.symbol}, side={self.side}, type={self.order_type}, status={self.status})>"


class Position(Base):
    """Open position model."""

    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("virtual_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    instrument_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    # Position details
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # PositionSide: long, short
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)

    # Prices
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    current_price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    mark_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # P&L
    unrealized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    total_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Risk management
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    take_profit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    trailing_stop: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    trailing_activated: Mapped[bool] = mapped_column(Boolean, default=False)

    # Margin
    margin_used: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    leverage: Mapped[float] = mapped_column(default=1.0)

    # Timing
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Strategy/Agent linkage
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Relationships
    account: Mapped["VirtualAccount"] = relationship("VirtualAccount", back_populates="positions")
    instrument: Mapped["Instrument"] = relationship("Instrument", lazy="joined")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="position", lazy="dynamic")

    __table_args__ = (
        Index("ix_position_account_symbol", "account_id", "symbol"),
        Index("ix_position_side", "side"),
    )

    def __repr__(self) -> str:
        return f"<Position(symbol={self.symbol}, side={self.side}, qty={self.quantity}, pnl={self.unrealized_pnl})>"


class Trade(Base):
    """Executed trade model (filled order)."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("virtual_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    instrument_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    position_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("positions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    order_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Trade details
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # buy/sell
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # long/short (position direction)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)

    # Costs
    commission: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    swap: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    spread_cost: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    slippage: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))

    # P&L
    pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    pnl_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Risk
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    take_profit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # Strategy/Agent
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)

    # Timing
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    # Metadata
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Relationships
    account: Mapped["VirtualAccount"] = relationship("VirtualAccount", back_populates="trades")
    instrument: Mapped["Instrument"] = relationship("Instrument", lazy="joined")
    position: Mapped[Optional["Position"]] = relationship("Position", back_populates="trades")
    order: Mapped[Optional["Order"]] = relationship("Order", back_populates="trades")

    __table_args__ = (
        Index("ix_trade_account_executed", "account_id", "executed_at"),
        Index("ix_trade_symbol_executed", "symbol", "executed_at"),
        Index("ix_trade_strategy", "strategy_id"),
        Index("ix_trade_agent", "agent_id"),
    )

    def __repr__(self) -> str:
        return f"<Trade(symbol={self.symbol}, side={self.side}, qty={self.quantity}, price={self.price}, pnl={self.pnl})>"


class EquityCurvePoint(Base):
    """Equity curve snapshot for performance tracking."""

    __tablename__ = "equity_curve"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("virtual_accounts.id", ondelete="CASCADE"), nullable=False, index=True
    )

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    equity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    drawdown_pct: Mapped[float] = mapped_column(default=0.0)
    open_positions: Mapped[int] = mapped_column(Integer, default=0)
    daily_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Relationships
    account: Mapped["VirtualAccount"] = relationship("VirtualAccount", back_populates="equity_curve")

    __table_args__ = (
        UniqueConstraint("account_id", "timestamp", name="uq_equity_account_timestamp"),
        Index("ix_equity_account_timestamp", "account_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<EquityCurvePoint(account={self.account_id}, ts={self.timestamp}, equity={self.equity})>"


class Strategy(Base):
    """Trading strategy model."""

    __tablename__ = "strategies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Classification
    strategy_type: Mapped[StrategyType] = mapped_column(Enum(StrategyType), default=StrategyType.ALGORITHMIC, nullable=False)
    asset_classes: Mapped[List[AssetClass]] = mapped_column(SQLiteJSON, nullable=True)
    timeframes: Mapped[List[str]] = mapped_column(SQLiteJSON, nullable=True)  # Timeframe values
    symbols: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)

    # Status
    status: Mapped[StrategyStatus] = mapped_column(Enum(StrategyStatus), default=StrategyStatus.DRAFT, nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)

    # Parameters (JSON schema for strategy parameters)
    parameters_schema: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    default_parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Code/Logic
    entry_logic: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Python code or expression
    exit_logic: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    risk_logic: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    indicator_config: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Performance (from backtesting)
    backtest_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("backtests.id", ondelete="SET NULL"), nullable=True)
    total_return: Mapped[Optional[float]] = mapped_column(nullable=True)
    annual_return: Mapped[Optional[float]] = mapped_column(nullable=True)
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)
    sortino_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)
    max_drawdown: Mapped[Optional[float]] = mapped_column(nullable=True)
    win_rate: Mapped[Optional[float]] = mapped_column(nullable=True)
    profit_factor: Mapped[Optional[float]] = mapped_column(nullable=True)
    expectancy: Mapped[Optional[float]] = mapped_column(nullable=True)
    total_trades: Mapped[int] = mapped_column(Integer, default=0)

    # Risk limits (strategy-specific)
    max_position_size_pct: Mapped[float] = mapped_column(default=10.0)
    max_daily_trades: Mapped[int] = mapped_column(Integer, default=10)
    max_concurrent_positions: Mapped[int] = mapped_column(Integer, default=5)
    stop_loss_pct: Mapped[Optional[float]] = mapped_column(nullable=True)
    take_profit_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Metadata
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    author: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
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
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    parent: Mapped[Optional["Strategy"]] = relationship("Strategy", remote_side=[id], backref="children")
    backtest: Mapped[Optional["Backtest"]] = relationship("Backtest", foreign_keys=[backtest_id])
    signals: Mapped[List["Signal"]] = relationship("Signal", back_populates="strategy", lazy="dynamic")
    agent_configs: Mapped[List["AgentStrategyConfig"]] = relationship("AgentStrategyConfig", back_populates="strategy", lazy="dynamic")

    __table_args__ = (
        Index("ix_strategy_status_type", "status", "strategy_type"),
        Index("ix_strategy_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Strategy(name={self.name}, type={self.strategy_type.value}, status={self.status.value})>"


class Signal(Base):
    """Trading signal generated by agents/strategies."""

    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    instrument_id: Mapped[int] = mapped_column(Integer, ForeignKey("instruments.id", ondelete="RESTRICT"), nullable=False, index=True)

    # Signal details
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    signal_type: Mapped[str] = mapped_column(String(20), nullable=False)  # SignalType
    strength: Mapped[str] = mapped_column(String(20), default="moderate", nullable=False)  # SignalStrength

    # Prices
    price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    take_profit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # Sizing
    suggested_quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    suggested_risk_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Validation
    is_validated: Mapped[bool] = mapped_column(Boolean, default=False)
    validated_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("agents.id", ondelete="SET NULL"), nullable=True)
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_check_passed: Mapped[Optional[bool]] = mapped_column(nullable=True)
    risk_check_details: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Execution
    is_executed: Mapped[bool] = mapped_column(Boolean, default=False)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    order_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)

    # Metadata
    reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    indicator_values: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    market_context: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    strategy: Mapped[Optional["Strategy"]] = relationship("Strategy", back_populates="signals")
    agent: Mapped[Optional["Agent"]] = relationship("Agent", back_populates="signals", foreign_keys=[agent_id])
    validator: Mapped[Optional["Agent"]] = relationship("Agent", back_populates="validated_signals", foreign_keys=[validated_by])
    instrument: Mapped["Instrument"] = relationship("Instrument", lazy="joined")

    __table_args__ = (
        Index("ix_signal_symbol_created", "symbol", "created_at"),
        Index("ix_signal_agent_created", "agent_id", "created_at"),
        Index("ix_signal_validated", "is_validated"),
    )

    def __repr__(self) -> str:
        return f"<Signal(symbol={self.symbol}, type={self.signal_type}, strength={self.strength}, price={self.price})>"


class Agent(Base):
    """Trading agent model."""

    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)  # e.g., "AGENT_01"
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Type and role
    agent_type: Mapped[str] = mapped_column(String(50), nullable=False)  # master_supervisor, trend_analyst, etc.
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=5)

    # Status
    status: Mapped[AgentStatus] = mapped_column(Enum(AgentStatus), default=AgentStatus.STOPPED, nullable=False, index=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_system_agent: Mapped[bool] = mapped_column(Boolean, default=False)  # Core 10 agents

    # Configuration
    config_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    assigned_strategies: Mapped[Optional[List[int]]] = mapped_column(SQLiteJSON, nullable=True)  # Strategy IDs
    watched_symbols: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    watched_timeframes: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    run_interval_seconds: Mapped[int] = mapped_column(Integer, default=300)

    # Performance
    total_signals_generated: Mapped[int] = mapped_column(Integer, default=0)
    signals_accepted: Mapped[int] = mapped_column(Integer, default=0)
    signals_rejected: Mapped[int] = mapped_column(Integer, default=0)
    total_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    win_rate: Mapped[Optional[float]] = mapped_column(nullable=True)
    avg_profit_per_trade: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Health
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consecutive_errors: Mapped[int] = mapped_column(Integer, default=0)
    uptime_seconds: Mapped[int] = mapped_column(Integer, default=0)

    # Metadata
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
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    stopped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    signals: Mapped[List["Signal"]] = relationship("Signal", back_populates="agent", lazy="dynamic", foreign_keys="Signal.agent_id")
    validated_signals: Mapped[List["Signal"]] = relationship("Signal", back_populates="validator", lazy="dynamic", foreign_keys="Signal.validated_by")
    strategy_configs: Mapped[List["AgentStrategyConfig"]] = relationship("AgentStrategyConfig", back_populates="agent", lazy="dynamic")
    logs: Mapped[List["AgentLog"]] = relationship("AgentLog", back_populates="agent", lazy="dynamic")

    __table_args__ = (
        Index("ix_agent_type_status", "agent_type", "status"),
        Index("ix_agent_enabled", "is_enabled"),
    )

    def __repr__(self) -> str:
        return f"<Agent(id={self.agent_id}, name={self.name}, type={self.agent_type}, status={self.status.value})>"


class AgentStrategyConfig(Base):
    """Agent-Strategy configuration mapping."""

    __tablename__ = "agent_strategy_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False)

    # Allocation
    allocation_pct: Mapped[float] = mapped_column(default=100.0)
    max_position_size_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Overrides
    parameter_overrides: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # Performance tracking
    signals_generated: Mapped[int] = mapped_column(Integer, default=0)
    total_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    agent: Mapped["Agent"] = relationship("Agent", back_populates="strategy_configs")
    strategy: Mapped["Strategy"] = relationship("Strategy", back_populates="agent_configs")

    __table_args__ = (
        UniqueConstraint("agent_id", "strategy_id", name="uq_agent_strategy"),
    )

    def __repr__(self) -> str:
        return f"<AgentStrategyConfig(agent={self.agent_id}, strategy={self.strategy_id}, alloc={self.allocation_pct})>"


class AgentLog(Base):
    """Agent activity log."""

    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(Integer, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)

    level: Mapped[str] = mapped_column(String(20), nullable=False)  # DEBUG, INFO, WARNING, ERROR, CRITICAL
    message: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Related entities
    symbol: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    signal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("signals.id", ondelete="SET NULL"), nullable=True)
    order_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("orders.id", ondelete="SET NULL"), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

    # Relationships
    agent: Mapped["Agent"] = relationship("Agent", back_populates="logs")

    __table_args__ = (
        Index("ix_agent_log_agent_level", "agent_id", "level"),
        Index("ix_agent_log_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AgentLog(agent={self.agent_id}, level={self.level}, msg={self.message[:50]})>"