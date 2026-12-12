"""Backtesting and optimization models."""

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


class BacktestStatus(str, enum.Enum):
    """Backtest status enumeration."""
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    VALIDATING = "validating"


class BacktestMode(str, enum.Enum):
    """Backtest mode enumeration."""
    SIMPLE = "simple"  # Single backtest
    WALK_FORWARD = "walk_forward"  # Walk-forward analysis
    MONTE_CARLO = "monte_carlo"  # Monte Carlo simulation
    OPTIMIZATION = "optimization"  # Parameter optimization


class DataSplit(str, enum.Enum):
    """Data split for validation."""
    TRAIN = "train"
    VALIDATION = "validation"
    TEST = "test"
    FULL = "full"


class OptimizationMethod(str, enum.Enum):
    """Optimization method enumeration."""
    GRID_SEARCH = "grid_search"
    RANDOM_SEARCH = "random_search"
    BAYESIAN = "bayesian"
    GENETIC = "genetic"
    PARTICLE_SWARM = "particle_swarm"
    DIFFERENTIAL_EVOLUTION = "differential_evolution"


class Backtest(Base):
    """Backtest run model."""

    __tablename__ = "backtests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Strategy
    strategy_id: Mapped[int] = mapped_column(Integer, ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False, index=True)
    strategy_version: Mapped[int] = mapped_column(Integer, default=1)

    # Configuration
    mode: Mapped[BacktestMode] = mapped_column(Enum(BacktestMode), default=BacktestMode.SIMPLE, nullable=False)
    status: Mapped[BacktestStatus] = mapped_column(Enum(BacktestStatus), default=BacktestStatus.PENDING, nullable=False, index=True)

    # Data range
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(20), nullable=False)  # Timeframe value
    symbols: Mapped[List[str]] = mapped_column(SQLiteJSON, nullable=False, default=list)

    # Data splits
    train_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    train_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    validation_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    validation_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    test_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    test_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Initial capital
    initial_balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("100000"))
    base_currency: Mapped[str] = mapped_column(String(10), default="USD")

    # Transaction costs
    spread_pips: Mapped[Optional[float]] = mapped_column(nullable=True)
    commission_per_lot: Mapped[Optional[float]] = mapped_column(nullable=True)
    commission_per_share: Mapped[Optional[float]] = mapped_column(nullable=True)
    slippage_pips: Mapped[Optional[float]] = mapped_column(nullable=True)
    financing_enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    # Execution assumptions
    execution_delay_ms: Mapped[int] = mapped_column(Integer, default=50)
    fill_model: Mapped[str] = mapped_column(String(50), default="next_open")  # next_open, next_close, vwap, realistic
    allow_partial_fills: Mapped[bool] = mapped_column(Boolean, default=True)
    max_slippage_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Risk management in backtest
    max_position_size_pct: Mapped[float] = mapped_column(default=10.0)
    max_positions: Mapped[int] = mapped_column(Integer, default=10)
    stop_loss_pct: Mapped[Optional[float]] = mapped_column(nullable=True)
    take_profit_pct: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Walk-forward settings
    wf_train_window: Mapped[Optional[int]] = mapped_column(nullable=True)  # days
    wf_test_window: Mapped[Optional[int]] = mapped_column(nullable=True)  # days
    wf_step: Mapped[Optional[int]] = mapped_column(nullable=True)  # days
    wf_anchored: Mapped[bool] = mapped_column(Boolean, default=True)

    # Monte Carlo settings
    mc_runs: Mapped[Optional[int]] = mapped_column(nullable=True)
    mc_confidence_level: Mapped[float] = mapped_column(default=0.95)

    # Results (summary)
    total_return: Mapped[Optional[float]] = mapped_column(nullable=True)
    annual_return: Mapped[Optional[float]] = mapped_column(nullable=True)
    volatility: Mapped[Optional[float]] = mapped_column(nullable=True)
    sharpe_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)
    sortino_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)
    calmar_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)
    max_drawdown: Mapped[Optional[float]] = mapped_column(nullable=True)
    max_drawdown_duration: Mapped[Optional[int]] = mapped_column(nullable=True)  # days

    # Trade statistics
    total_trades: Mapped[int] = mapped_column(Integer, default=0)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0)
    losing_trades: Mapped[int] = mapped_column(Integer, default=0)
    win_rate: Mapped[Optional[float]] = mapped_column(nullable=True)
    profit_factor: Mapped[Optional[float]] = mapped_column(nullable=True)
    expectancy: Mapped[Optional[float]] = mapped_column(nullable=True)
    avg_win: Mapped[Optional[float]] = mapped_column(nullable=True)
    avg_loss: Mapped[Optional[float]] = mapped_column(nullable=True)
    largest_win: Mapped[Optional[float]] = mapped_column(nullable=True)
    largest_loss: Mapped[Optional[float]] = mapped_column(nullable=True)
    avg_trade_duration: Mapped[Optional[float]] = mapped_column(nullable=True)  # hours

    # Risk metrics
    var_95: Mapped[Optional[float]] = mapped_column(nullable=True)
    var_99: Mapped[Optional[float]] = mapped_column(nullable=True)
    expected_shortfall: Mapped[Optional[float]] = mapped_column(nullable=True)
    tail_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Performance by period
    monthly_returns: Mapped[Optional[Dict[str, float]]] = mapped_column(SQLiteJSON, nullable=True)
    yearly_returns: Mapped[Optional[Dict[str, float]]] = mapped_column(SQLiteJSON, nullable=True)

    # Performance by symbol
    performance_by_symbol: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Monte Carlo results
    mc_results: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Walk-forward results
    wf_results: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(SQLiteJSON, nullable=True)

    # Error info
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_traceback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Progress
    progress_pct: Mapped[float] = mapped_column(default=0.0)
    current_step: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Metadata
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    config_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # For caching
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
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Relationships
    strategy: Mapped["Strategy"] = relationship("Strategy", foreign_keys=[strategy_id])
    trades: Mapped[List["BacktestTrade"]] = relationship("BacktestTrade", back_populates="backtest", lazy="dynamic")
    equity_curve: Mapped[List["BacktestEquityPoint"]] = relationship("BacktestEquityPoint", back_populates="backtest", lazy="dynamic")
    optimization: Mapped[Optional["OptimizationRun"]] = relationship("OptimizationRun", uselist=False, primaryjoin="OptimizationRun.backtest_id == Backtest.id")

    __table_args__ = (
        Index("ix_backtest_strategy_status", "strategy_id", "status"),
        Index("ix_backtest_dates", "start_date", "end_date"),
        Index("ix_backtest_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Backtest(name={self.name}, strategy={self.strategy_id}, status={self.status.value})>"


class BacktestTrade(Base):
    """Individual trade from backtest."""

    __tablename__ = "backtest_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_id: Mapped[int] = mapped_column(Integer, ForeignKey("backtests.id", ondelete="CASCADE"), nullable=False, index=True)

    # Trade identification
    trade_number: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_signal_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    exit_signal_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Instrument
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)

    # Direction
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # long/short

    # Entry
    entry_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    entry_signal_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    entry_slippage: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    entry_commission: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))

    # Exit
    exit_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    exit_signal_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    exit_slippage: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    exit_commission: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))
    exit_reason: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # stop_loss, take_profit, signal, end_of_data

    # Position
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    leverage: Mapped[float] = mapped_column(default=1.0)

    # P&L
    gross_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    net_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    pnl_pct: Mapped[Optional[float]] = mapped_column(nullable=True)
    mae: Mapped[Optional[float]] = mapped_column(nullable=True)  # Maximum Adverse Excursion
    mfe: Mapped[Optional[float]] = mapped_column(nullable=True)  # Maximum Favorable Excursion

    # Duration
    duration_hours: Mapped[Optional[float]] = mapped_column(nullable=True)
    duration_bars: Mapped[Optional[int]] = mapped_column(nullable=True)

    # Risk
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    take_profit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    initial_risk: Mapped[Optional[float]] = mapped_column(nullable=True)
    risk_reward_ratio: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Financing
    financing_cost: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0"))

    # Metadata
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Relationships
    backtest: Mapped["Backtest"] = relationship("Backtest", back_populates="trades")

    __table_args__ = (
        Index("ix_backtest_trade_backtest_entry", "backtest_id", "entry_date"),
        Index("ix_backtest_trade_symbol", "symbol"),
        Index("ix_backtest_trade_direction", "direction"),
    )

    def __repr__(self) -> str:
        return f"<BacktestTrade(bt={self.backtest_id}, #{self.trade_number}, {self.symbol} {self.direction}, pnl={self.net_pnl})>"


class BacktestEquityPoint(Base):
    """Equity curve point from backtest."""

    __tablename__ = "backtest_equity_curve"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_id: Mapped[int] = mapped_column(Integer, ForeignKey("backtests.id", ondelete="CASCADE"), nullable=False, index=True)

    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    equity: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    drawdown: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    drawdown_pct: Mapped[float] = mapped_column(default=0.0)
    open_positions: Mapped[int] = mapped_column(Integer, default=0)
    daily_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Position details
    long_exposure: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))
    short_exposure: Mapped[Decimal] = mapped_column(Numeric(18, 2), default=Decimal("0"))

    # Relationships
    backtest: Mapped["Backtest"] = relationship("Backtest", back_populates="equity_curve")

    __table_args__ = (
        UniqueConstraint("backtest_id", "timestamp", name="uq_bt_equity_backtest_time"),
        Index("ix_bt_equity_backtest_time", "backtest_id", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<BacktestEquityPoint(bt={self.backtest_id}, ts={self.timestamp}, equity={self.equity})>"


class OptimizationRun(Base):
    """Parameter optimization run."""

    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_id: Mapped[int] = mapped_column(Integer, ForeignKey("backtests.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # Configuration
    method: Mapped[OptimizationMethod] = mapped_column(Enum(OptimizationMethod), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)  # pending, running, completed, failed

    # Parameter space
    parameter_space: Mapped[Dict[str, Any]] = mapped_column(SQLiteJSON, nullable=False)  # {param: {min, max, step, type}}
    fixed_parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Objective
    objective_function: Mapped[str] = mapped_column(String(100), default="sharpe_ratio")  # Metric to optimize
    objective_direction: Mapped[str] = mapped_column(String(10), default="maximize")  # maximize, minimize
    constraints: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(SQLiteJSON, nullable=True)

    # Settings
    max_iterations: Mapped[int] = mapped_column(Integer, default=100)
    max_time_seconds: Mapped[Optional[int]] = mapped_column(nullable=True)
    population_size: Mapped[Optional[int]] = mapped_column(nullable=True)
    random_seed: Mapped[Optional[int]] = mapped_column(nullable=True)

    # Results
    best_parameters: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)
    best_score: Mapped[Optional[float]] = mapped_column(nullable=True)
    best_backtest_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("backtests.id", ondelete="SET NULL"), nullable=True)

    # All trials
    trials: Mapped[Optional[List[Dict[str, Any]]]] = mapped_column(SQLiteJSON, nullable=True)
    completed_trials: Mapped[int] = mapped_column(Integer, default=0)
    failed_trials: Mapped[int] = mapped_column(Integer, default=0)

    # Progress
    progress_pct: Mapped[float] = mapped_column(default=0.0)

    # Error
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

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
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(nullable=True)

    # Relationships
    backtest: Mapped["Backtest"] = relationship("Backtest", foreign_keys=[backtest_id])
    best_backtest: Mapped[Optional["Backtest"]] = relationship("Backtest", foreign_keys=[best_backtest_id])

    def __repr__(self) -> str:
        return f"<OptimizationRun(bt={self.backtest_id}, method={self.method.value}, status={self.status})>"


class StrategyComparison(Base):
    """Strategy comparison results."""

    __tablename__ = "strategy_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Compared strategies
    strategy_ids: Mapped[List[int]] = mapped_column(SQLiteJSON, nullable=False)
    backtest_ids: Mapped[List[int]] = mapped_column(SQLiteJSON, nullable=False)

    # Comparison period
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Metrics compared
    metrics: Mapped[List[str]] = mapped_column(SQLiteJSON, nullable=False, default=list)

    # Results (JSON)
    results: Mapped[Dict[str, Any]] = mapped_column(SQLiteJSON, nullable=False)
    rankings: Mapped[Optional[Dict[str, List[int]]]] = mapped_column(SQLiteJSON, nullable=True)  # metric -> ranked strategy IDs

    # Statistical tests
    statistical_tests: Mapped[Optional[Dict[str, Any]]] = mapped_column(SQLiteJSON, nullable=True)

    # Metadata
    created_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)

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
        return f"<StrategyComparison(name={self.name}, strategies={len(self.strategy_ids)})>"