"""Universal market data models."""

import enum
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List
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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON

from app.core.database import Base


class AssetClass(str, enum.Enum):
    """Asset class enumeration."""
    FOREX = "forex"
    METALS = "metals"
    INDICES = "indices"
    STOCKS = "stocks"
    CRYPTO = "crypto"
    FUTURES = "futures"
    OPTIONS = "options"
    BONDS = "bonds"
    ETF = "etf"


class Exchange(str, enum.Enum):
    """Exchange enumeration."""
    # Forex
    INTERBANK = "interbank"
    OANDA = "oanda"
    FXCM = "fxcm"
    # Metals
    LBMA = "lbma"
    COMEX = "comex"
    # Indices
    CME = "cme"
    EUREX = "eurex"
    ICE = "ice"
    # Stocks
    NASDAQ = "nasdaq"
    NYSE = "nyse"
    B3 = "b3"
    LSE = "lse"
    TSE = "tse"
    # Crypto
    BINANCE = "binance"
    COINBASE = "coinbase"
    KRAKEN = "kraken"
    BYBIT = "bybit"
    OKX = "okx"
    # Futures
    CBOT = "cbot"
    NYMEX = "nymex"
    CME_GROUP = "cme_group"


class Timeframe(str, enum.Enum):
    """Timeframe enumeration."""
    TICK = "tick"
    SECOND_1 = "1s"
    SECOND_5 = "5s"
    SECOND_15 = "15s"
    SECOND_30 = "30s"
    MINUTE_1 = "1m"
    MINUTE_3 = "3m"
    MINUTE_5 = "5m"
    MINUTE_15 = "15m"
    MINUTE_30 = "30m"
    HOUR_1 = "1h"
    HOUR_2 = "2h"
    HOUR_4 = "4h"
    HOUR_6 = "6h"
    HOUR_8 = "8h"
    HOUR_12 = "12h"
    DAY_1 = "1d"
    WEEK_1 = "1w"
    MONTH_1 = "1M"


class OrderSide(str, enum.Enum):
    """Order side enumeration."""
    BUY = "buy"
    SELL = "sell"


class OrderType(str, enum.Enum):
    """Order type enumeration."""
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"
    STOP_LIMIT = "stop_limit"
    TRAILING_STOP = "trailing_stop"


class OrderStatus(str, enum.Enum):
    """Order status enumeration."""
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    EXPIRED = "expired"


class PositionSide(str, enum.Enum):
    """Position side enumeration."""
    LONG = "long"
    SHORT = "short"
    FLAT = "flat"


class SignalType(str, enum.Enum):
    """Signal type enumeration."""
    ENTRY_LONG = "entry_long"
    ENTRY_SHORT = "entry_short"
    EXIT_LONG = "exit_long"
    EXIT_SHORT = "exit_short"
    ADD_LONG = "add_long"
    ADD_SHORT = "add_short"
    REDUCE_LONG = "reduce_long"
    REDUCE_SHORT = "reduce_short"
    HOLD = "hold"


class SignalStrength(str, enum.Enum):
    """Signal strength enumeration."""
    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"
    VERY_STRONG = "very_strong"


class AgentStatus(str, enum.Enum):
    """Agent status enumeration."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"
    STOPPING = "stopping"


class StrategyStatus(str, enum.Enum):
    """Strategy status enumeration."""
    DRAFT = "draft"
    TESTING = "testing"
    VALIDATED = "validated"
    ACTIVE = "active"
    PAUSED = "paused"
    ARCHIVED = "archived"
    FAILED = "failed"


class RiskAction(str, enum.Enum):
    """Risk action enumeration."""
    ALLOW = "allow"
    REJECT = "reject"
    REDUCE = "reduce"
    CLOSE_ALL = "close_all"
    HALT_TRADING = "halt_trading"


# Timeframe to seconds mapping
TIMEFRAME_SECONDS = {
    Timeframe.TICK: 0,
    Timeframe.SECOND_1: 1,
    Timeframe.SECOND_5: 5,
    Timeframe.SECOND_15: 15,
    Timeframe.SECOND_30: 30,
    Timeframe.MINUTE_1: 60,
    Timeframe.MINUTE_3: 180,
    Timeframe.MINUTE_5: 300,
    Timeframe.MINUTE_15: 900,
    Timeframe.MINUTE_30: 1800,
    Timeframe.HOUR_1: 3600,
    Timeframe.HOUR_2: 7200,
    Timeframe.HOUR_4: 14400,
    Timeframe.HOUR_6: 21600,
    Timeframe.HOUR_8: 28800,
    Timeframe.HOUR_12: 43200,
    Timeframe.DAY_1: 86400,
    Timeframe.WEEK_1: 604800,
    Timeframe.MONTH_1: 2592000,
}


class Instrument(Base):
    """Universal market instrument model."""

    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_class: Mapped[AssetClass] = mapped_column(Enum(AssetClass), nullable=False, index=True)
    exchange: Mapped[Exchange] = mapped_column(Enum(Exchange), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    quote_currency: Mapped[str] = mapped_column(String(10), nullable=False)

    # Contract specifications
    contract_size: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("1"))
    tick_size: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0.00001"))
    tick_value: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("1"))
    price_precision: Mapped[int] = mapped_column(Integer, default=5)
    lot_size: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("1"))
    min_lot: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0.01"))
    max_lot: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("100"))
    lot_step: Mapped[Decimal] = mapped_column(Numeric(18, 8), default=Decimal("0.01"))

    # Trading conditions
    spread_typical: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    spread_min: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    spread_max: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    commission_per_lot: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    commission_per_share: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    swap_long: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    swap_short: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    margin_requirement: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    leverage_max: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Session info
    trading_sessions: Mapped[Optional[dict]] = mapped_column(SQLiteJSON, nullable=True)
    timezone: Mapped[str] = mapped_column(String(50), default="UTC")
    market_hours: Mapped[Optional[dict]] = mapped_column(SQLiteJSON, nullable=True)

    # Metadata
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_tradable: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tags: Mapped[Optional[List[str]]] = mapped_column(SQLiteJSON, nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(SQLiteJSON, nullable=True)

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
    ohlcv_data: Mapped[List["OHLCVData"]] = relationship("OHLCVData", back_populates="instrument", lazy="dynamic")
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="instrument", lazy="dynamic")
    positions: Mapped[List["Position"]] = relationship("Position", back_populates="instrument", lazy="dynamic")

    __table_args__ = (
        Index("ix_instrument_asset_exchange", "asset_class", "exchange"),
        Index("ix_instrument_currency", "currency"),
    )

    def __repr__(self) -> str:
        return f"<Instrument(symbol={self.symbol}, asset_class={self.asset_class.value}, exchange={self.exchange.value})>"


class OHLCVData(Base):
    """Universal OHLCV data model."""

    __tablename__ = "ohlcv_data"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    timeframe: Mapped[Timeframe] = mapped_column(Enum(Timeframe), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)

    # OHLCV
    open: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    volume: Mapped[Decimal] = mapped_column(Numeric(24, 8), default=Decimal("0"))

    # Additional data
    vwap: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    trades_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    spread: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)

    # Data source tracking
    data_source: Mapped[str] = mapped_column(String(50), nullable=False, default="unknown")
    source_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_complete: Mapped[bool] = mapped_column(Boolean, default=True)
    quality_score: Mapped[Optional[float]] = mapped_column(nullable=True)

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
    instrument: Mapped["Instrument"] = relationship("Instrument", back_populates="ohlcv_data")

    __table_args__ = (
        UniqueConstraint("instrument_id", "timeframe", "timestamp", name="uq_ohlcv_instrument_timeframe_timestamp"),
        Index("ix_ohlcv_symbol_timeframe_timestamp", "symbol", "timeframe", "timestamp"),
        Index("ix_ohlcv_timestamp", "timestamp"),
    )

    def __repr__(self) -> str:
        return f"<OHLCVData(symbol={self.symbol}, tf={self.timeframe.value}, ts={self.timestamp}, close={self.close})>"


class DataSource(Base):
    """Data source tracking and metadata."""

    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    api_key_required: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_limit_per_minute: Mapped[int] = mapped_column(Integer, default=60)
    rate_limit_per_hour: Mapped[int] = mapped_column(Integer, default=1000)
    rate_limit_per_day: Mapped[int] = mapped_column(Integer, default=10000)
    supported_asset_classes: Mapped[List[AssetClass]] = mapped_column(SQLiteJSON, nullable=True)
    supported_timeframes: Mapped[List[Timeframe]] = mapped_column(SQLiteJSON, nullable=True)
    supported_exchanges: Mapped[List[Exchange]] = mapped_column(SQLiteJSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_free: Mapped[bool] = mapped_column(Boolean, default=True)
    terms_of_service_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    documentation_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    last_successful_fetch: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    total_requests: Mapped[int] = mapped_column(Integer, default=0)
    successful_requests: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<DataSource(name={self.name}, active={self.is_active})>"


class DataDownloadLog(Base):
    """Log of data downloads for audit trail."""

    __tablename__ = "data_download_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_source_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    instrument_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("instruments.id", ondelete="SET NULL"), nullable=True
    )
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    timeframe: Mapped[Timeframe] = mapped_column(Enum(Timeframe), nullable=False)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    records_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, default=0)
    records_skipped: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), nullable=False)  # success, partial, failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(nullable=True)
    file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        Index("ix_download_log_symbol_timeframe", "symbol", "timeframe"),
        Index("ix_download_log_created", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<DataDownloadLog(symbol={self.symbol}, tf={self.timeframe.value}, status={self.status})>"