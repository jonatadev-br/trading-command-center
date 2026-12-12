"""API routes for the trading command center."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, Any

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field
from sqlalchemy import select, and_, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from jose import jwt, JWTError

from app.core.database import get_db_session
from app.core.config import get_settings
from app.models import (
    Instrument,
    OHLCVData,
    DataSource,
    DataDownloadLog,
    VirtualAccount,
    Order,
    Position,
    Trade,
    EquityCurvePoint,
    Strategy,
    Signal,
    Agent,
    AgentLog,
    RiskRule,
    RiskCheck,
    RiskViolation,
    KillSwitch,
    PortfolioSnapshot,
    AuditLog,
    Backtest,
    BacktestTrade,
    BacktestEquityPoint,
    OptimizationRun,
    AssetClass,
    Exchange,
    Timeframe,
    OrderSide,
    OrderType,
    OrderStatus,
    PositionSide,
    SignalType,
    SignalStrength,
    StrategyStatus,
    StrategyType,
    AgentStatus,
    RiskRuleType,
    RiskRuleScope,
    RiskViolationAction,
    AuditEventType,
    BacktestStatus,
    BacktestMode,
)
from app.services.data_ingestion import data_ingestion_service
from app.services.strategies import strategy_engine, list_strategies
from app.services.backtesting import backtest_engine, BacktestConfig
from app.services.paper_trading import paper_trading_engine
from app.services.risk_engine import risk_engine
from app.services.mt5_connector import MT5Connector, initialize_mt5, MT5_AVAILABLE
from app.agents.base import agent_manager


router = APIRouter(prefix="/api/v1")
settings = get_settings()


# ==================== Pydantic Models ====================

class InstrumentCreate(BaseModel):
    symbol: str
    name: str
    asset_class: AssetClass
    exchange: Exchange
    currency: str = "USD"
    quote_currency: str = "USD"
    contract_size: Decimal = Decimal("1")
    tick_size: Decimal = Decimal("0.00001")
    price_precision: int = 5
    lot_size: Decimal = Decimal("1")
    min_lot: Decimal = Decimal("0.01")
    max_lot: Decimal = Decimal("100")
    spread_typical: Optional[Decimal] = None
    commission_per_lot: Optional[Decimal] = None
    swap_long: Optional[Decimal] = None
    swap_short: Optional[Decimal] = None
    leverage_max: Optional[int] = None
    trading_sessions: Optional[dict] = None
    timezone: str = "UTC"
    description: Optional[str] = None


class InstrumentResponse(BaseModel):
    id: int
    symbol: str
    name: str
    asset_class: AssetClass
    exchange: Exchange
    currency: str
    quote_currency: str
    price_precision: int
    is_active: bool
    is_tradable: bool

    class Config:
        from_attributes = True


class OHLCVResponse(BaseModel):
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    vwap: Optional[Decimal] = None


class DataDownloadRequest(BaseModel):
    source: str
    symbol: str
    timeframe: Timeframe
    start_date: datetime
    end_date: datetime
    asset_class: Optional[AssetClass] = None
    exchange: Optional[Exchange] = None


class CSVImportRequest(BaseModel):
    file_path: str
    symbol: str
    timeframe: Timeframe
    asset_class: AssetClass
    exchange: Exchange
    currency: str = "USD"
    quote_currency: str = "USD"


class AccountCreate(BaseModel):
    name: str
    initial_balance: Decimal = Decimal("100000")
    base_currency: str = "USD"
    max_daily_loss: Optional[Decimal] = None
    max_drawdown_pct: Optional[float] = None
    max_positions: int = 20
    max_leverage: float = 10.0
    auto_close_on_risk: bool = True
    simulate_latency_ms: int = 50
    simulate_slippage: bool = True
    description: Optional[str] = None


class OrderCreate(BaseModel):
    account_id: int
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None
    stop_loss: Optional[Decimal] = None
    take_profit: Optional[Decimal] = None
    strategy_id: Optional[int] = None
    agent_id: Optional[int] = None


class StrategyCreate(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    strategy_type: StrategyType = StrategyType.ALGORITHMIC
    asset_classes: List[AssetClass] = []
    timeframes: List[str] = []
    symbols: Optional[List[str]] = None
    parameters_schema: Optional[dict] = None
    default_parameters: Optional[dict] = None
    entry_logic: Optional[str] = None
    exit_logic: Optional[str] = None
    risk_logic: Optional[str] = None
    indicator_config: Optional[dict] = None
    max_position_size_pct: float = 10.0
    max_daily_trades: int = 10
    max_concurrent_positions: int = 5
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None
    tags: Optional[List[str]] = None


class BacktestCreate(BaseModel):
    name: str
    description: Optional[str] = None
    strategy_id: int
    mode: BacktestMode = BacktestMode.SIMPLE
    start_date: datetime
    end_date: datetime
    timeframe: Timeframe
    symbols: List[str]
    initial_balance: Decimal = Decimal("100000")
    base_currency: str = "USD"
    spread_pips: Optional[float] = None
    commission_per_lot: Optional[float] = None
    slippage_pips: Optional[float] = None
    execution_delay_ms: int = 50
    fill_model: str = "next_open"
    max_position_size_pct: float = 10.0
    max_positions: int = 10
    wf_train_window: Optional[int] = None
    wf_test_window: Optional[int] = None
    wf_step: Optional[int] = None
    mc_runs: Optional[int] = None


class RiskRuleCreate(BaseModel):
    name: str
    display_name: str
    description: Optional[str] = None
    rule_type: RiskRuleType
    scope: RiskRuleScope = RiskRuleScope.GLOBAL
    scope_id: Optional[int] = None
    parameters: dict = {}
    threshold_value: Optional[float] = None
    threshold_operator: str = ">="
    violation_action: RiskViolationAction = RiskViolationAction.REJECT_ORDER
    warning_threshold_pct: Optional[float] = None
    is_blocking: bool = True
    priority: int = 100


# ==================== MT5 Models ====================

class MT5InitRequest(BaseModel):
    login: Optional[int] = None
    password: Optional[str] = None
    server: Optional[str] = None
    path: Optional[str] = None
    timeout: int = 60000
    portable: bool = False


class MT5SymbolRequest(BaseModel):
    symbol: str


class MT5OrderRequest(BaseModel):
    symbol: str
    order_type: str  # buy, sell, buy_limit, sell_limit, buy_stop, sell_stop, buy_stop_limit, sell_stop_limit
    volume: float
    price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    deviation: int = 20
    magic: int = 0
    comment: str = ""


class MT5SymbolInfoResponse(BaseModel):
    name: str
    description: str
    currency_base: str
    currency_profit: str
    digits: int
    spread: int
    min_lot: float
    max_lot: float
    lot_step: float
    swap_long: Optional[float] = None
    swap_short: Optional[float] = None


class MT5AccountInfoResponse(BaseModel):
    login: int
    balance: float
    equity: float
    margin: float
    margin_free: float
    margin_level: float
    currency: str
    leverage: int
    profit: float


class MT5PositionResponse(BaseModel):
    ticket: int
    symbol: str
    type: str
    volume: float
    price_open: float
    price_current: float
    sl: float
    tp: float
    profit: float
    swap: float
    commission: float
    magic: int
    comment: str


class MT5OrderResponse(BaseModel):
    ticket: int
    symbol: str
    type: str
    volume: float
    volume_current: float
    price_open: float
    price_current: float
    sl: float
    tp: float
    magic: int
    comment: str
    state: str


# ==================== Market Data Routes ====================

@router.get("/instruments", response_model=List[InstrumentResponse])
async def list_instruments(
    asset_class: Optional[AssetClass] = None,
    exchange: Optional[Exchange] = None,
    active_only: bool = True,
    session: AsyncSession = Depends(get_db_session),
):
    """List all instruments."""
    query = select(Instrument)
    if asset_class:
        query = query.where(Instrument.asset_class == asset_class)
    if exchange:
        query = query.where(Instrument.exchange == exchange)
    if active_only:
        query = query.where(Instrument.is_active == True)
    query = query.order_by(Instrument.symbol)

    result = await session.execute(query)
    return result.scalars().all()


@router.post("/instruments", response_model=InstrumentResponse)
async def create_instrument(
    instrument: InstrumentCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new instrument."""
    db_instrument = Instrument(**instrument.model_dump())
    session.add(db_instrument)
    await session.commit()
    await session.refresh(db_instrument)
    return db_instrument


@router.get("/instruments/{symbol}", response_model=InstrumentResponse)
async def get_instrument(
    symbol: str,
    session: AsyncSession = Depends(get_db_session),
):
    """Get instrument by symbol."""
    result = await session.execute(
        select(Instrument).where(Instrument.symbol == symbol.upper())
    )
    instrument = result.scalar_one_or_none()
    if not instrument:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return instrument


@router.get("/instruments/{symbol}/ohlcv", response_model=List[OHLCVResponse])
async def get_ohlcv(
    symbol: str,
    timeframe: Timeframe = Timeframe.HOUR_1,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = 1000,
    session: AsyncSession = Depends(get_db_session),
):
    """Get OHLCV data for an instrument."""
    result = await session.execute(
        select(Instrument).where(Instrument.symbol == symbol.upper())
    )
    instrument = result.scalar_one_or_none()
    if not instrument:
        raise HTTPException(status_code=404, detail="Instrument not found")

    query = select(OHLCVData).where(
        and_(
            OHLCVData.instrument_id == instrument.id,
            OHLCVData.timeframe == timeframe,
        )
    )

    if start_date:
        query = query.where(OHLCVData.timestamp >= start_date)
    if end_date:
        query = query.where(OHLCVData.timestamp <= end_date)

    query = query.order_by(OHLCVData.timestamp.desc()).limit(limit)
    result = await session.execute(query)
    records = list(reversed(result.scalars().all()))

    return [
        OHLCVResponse(
            timestamp=r.timestamp,
            open=r.open,
            high=r.high,
            low=r.low,
            close=r.close,
            volume=r.volume,
            vwap=r.vwap,
        )
        for r in records
    ]


@router.post("/data/download")
async def download_data(
    request: DataDownloadRequest,
    session: AsyncSession = Depends(get_db_session),
):
    """Download data from a source."""
    try:
        result = await data_ingestion_service.download_from_source(
            source=request.source,
            symbol=request.symbol,
            timeframe=request.timeframe,
            start_date=request.start_date,
            end_date=request.end_date,
            asset_class=request.asset_class,
            exchange=request.exchange,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/data/import-csv")
async def import_csv(
    request: CSVImportRequest,
    session: AsyncSession = Depends(get_db_session),
):
    """Import data from CSV file."""
    try:
        result = await data_ingestion_service.import_csv(
            file_path=request.file_path,
            symbol=request.symbol,
            timeframe=request.timeframe,
            asset_class=request.asset_class,
            exchange=request.exchange,
            currency=request.currency,
            quote_currency=request.quote_currency,
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/data/sources")
async def list_data_sources(
    session: AsyncSession = Depends(get_db_session),
):
    """List all data sources."""
    result = await session.execute(select(DataSource).order_by(DataSource.name))
    return result.scalars().all()


@router.get("/data/quality/{symbol}")
async def check_data_quality(
    symbol: str,
    timeframe: Timeframe = Timeframe.HOUR_1,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    session: AsyncSession = Depends(get_db_session),
):
    """Check data quality for a symbol."""
    if not start_date:
        start_date = datetime(1970, 1, 1, tzinfo=timezone.utc)
    if not end_date:
        end_date = datetime.now(timezone.utc)

    result = await data_ingestion_service.validate_data_quality(
        symbol=symbol,
        timeframe=timeframe,
        start_date=start_date,
        end_date=end_date,
    )
    return result


# ==================== Account Routes ====================

@router.post("/accounts", response_model=dict)
async def create_account(
    account: AccountCreate,
):
    """Create a new virtual account."""
    try:
        result = await paper_trading_engine.create_account(
            name=account.name,
            initial_balance=account.initial_balance,
            base_currency=account.base_currency,
            max_daily_loss=account.max_daily_loss,
            max_drawdown_pct=account.max_drawdown_pct,
            max_positions=account.max_positions,
            max_leverage=account.max_leverage,
            auto_close_on_risk=account.auto_close_on_risk,
            simulate_latency_ms=account.simulate_latency_ms,
            simulate_slippage=account.simulate_slippage,
            description=account.description,
        )
        return {"success": True, "account_id": result.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/accounts")
async def list_accounts(
    session: AsyncSession = Depends(get_db_session),
):
    """List all virtual accounts."""
    result = await session.execute(
        select(VirtualAccount).order_by(VirtualAccount.created_at.desc())
    )
    accounts = result.scalars().all()
    return [
        {
            "id": a.id,
            "name": a.name,
            "type": a.account_type.value,
            "status": a.status.value,
            "balance": float(a.current_balance),
            "equity": float(a.equity),
            "drawdown": float(a.current_drawdown),
            "open_positions": 0,  # Would query
        }
        for a in accounts
    ]


@router.get("/accounts/{account_id}")
async def get_account(
    account_id: int,
):
    """Get account summary."""
    summary = await paper_trading_engine.get_account_summary(account_id)
    if not summary:
        raise HTTPException(status_code=404, detail="Account not found")
    return summary


@router.post("/accounts/{account_id}/orders")
async def place_order(
    account_id: int,
    order: OrderCreate,
):
    """Place an order."""
    try:
        result = await paper_trading_engine.place_order(
            account_id=account_id,
            symbol=order.symbol,
            side=order.side,
            order_type=order.order_type,
            quantity=order.quantity,
            price=order.price,
            stop_price=order.stop_price,
            stop_loss=order.stop_loss,
            take_profit=order.take_profit,
            strategy_id=order.strategy_id,
            agent_id=order.agent_id,
        )
        return {"success": True, "order_id": result.id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/orders/{order_id}")
async def cancel_order(order_id: int):
    """Cancel a pending order."""
    success = await paper_trading_engine.cancel_order(order_id)
    if not success:
        raise HTTPException(status_code=404, detail="Order not found or not cancellable")
    return {"success": True}


@router.post("/positions/{position_id}/close")
async def close_position(position_id: int):
    """Close a position."""
    success = await paper_trading_engine.close_position(position_id)
    if not success:
        raise HTTPException(status_code=404, detail="Position not found or already closed")
    return {"success": True}


# ==================== Strategy Routes ====================

@router.get("/strategies")
async def list_strategies_api(
    status: Optional[StrategyStatus] = None,
    session: AsyncSession = Depends(get_db_session),
):
    """List all strategies."""
    query = select(Strategy)
    if status:
        query = query.where(Strategy.status == status)
    query = query.order_by(Strategy.created_at.desc())

    result = await session.execute(query)
    strategies = result.scalars().all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "display_name": s.display_name,
            "type": s.strategy_type.value,
            "status": s.status.value,
            "total_return": float(s.total_return) if s.total_return else None,
            "sharpe": s.sharpe_ratio,
            "max_dd": s.max_drawdown,
            "win_rate": s.win_rate,
            "trades": s.total_trades,
        }
        for s in strategies
    ]


@router.post("/strategies")
async def create_strategy(
    strategy: StrategyCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new strategy."""
    db_strategy = Strategy(**strategy.model_dump())
    session.add(db_strategy)
    await session.commit()
    await session.refresh(db_strategy)
    return {"success": True, "strategy_id": db_strategy.id}


@router.get("/strategies/registry")
async def get_strategy_registry():
    """Get list of available strategy types."""
    return list_strategies()


# ==================== Backtesting Routes ====================

@router.post("/backtests")
async def create_backtest(
    backtest: BacktestCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a new backtest."""
    db_backtest = Backtest(**backtest.model_dump())
    session.add(db_backtest)
    await session.commit()
    await session.refresh(db_backtest)
    return {"success": True, "backtest_id": db_backtest.id}


@router.post("/backtests/{backtest_id}/run")
async def run_backtest(backtest_id: int):
    """Run a backtest."""
    try:
        # Run in background
        asyncio.create_task(backtest_engine.run_backtest(backtest_id))
        return {"success": True, "message": "Backtest started"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/backtests/{backtest_id}")
async def get_backtest(
    backtest_id: int,
    session: AsyncSession = Depends(get_db_session),
):
    """Get backtest results."""
    result = await session.execute(
        select(Backtest).where(Backtest.id == backtest_id)
    )
    backtest = result.scalar_one_or_none()
    if not backtest:
        raise HTTPException(status_code=404, detail="Backtest not found")

    # Get trades
    trades_result = await session.execute(
        select(BacktestTrade).where(BacktestTrade.backtest_id == backtest_id)
        .order_by(BacktestTrade.trade_number)
    )
    trades = trades_result.scalars().all()

    # Get equity curve
    equity_result = await session.execute(
        select(BacktestEquityPoint).where(BacktestEquityPoint.backtest_id == backtest_id)
        .order_by(BacktestEquityPoint.timestamp)
    )
    equity = equity_result.scalars().all()

    return {
        "backtest": {
            "id": backtest.id,
            "name": backtest.name,
            "status": backtest.status.value,
            "total_return": backtest.total_return,
            "annual_return": backtest.annual_return,
            "sharpe_ratio": backtest.sharpe_ratio,
            "max_drawdown": backtest.max_drawdown,
            "total_trades": backtest.total_trades,
            "winning_trades": backtest.winning_trades,
            "losing_trades": backtest.losing_trades,
            "win_rate": backtest.win_rate,
            "profit_factor": backtest.profit_factor,
            "expectancy": backtest.expectancy,
        },
        "trades": [
            {
                "number": t.trade_number,
                "symbol": t.symbol,
                "direction": t.direction,
                "entry_date": t.entry_date.isoformat() if t.entry_date else None,
                "exit_date": t.exit_date.isoformat() if t.exit_date else None,
                "entry_price": float(t.entry_price),
                "exit_price": float(t.exit_price) if t.exit_price else None,
                "quantity": float(t.quantity),
                "net_pnl": float(t.net_pnl),
                "exit_reason": t.exit_reason,
            }
            for t in trades
        ],
        "equity_curve": [
            {
                "timestamp": e.timestamp.isoformat(),
                "equity": float(e.equity),
                "drawdown": float(e.drawdown),
                "drawdown_pct": e.drawdown_pct,
            }
            for e in equity
        ],
    }


@router.get("/backtests")
async def list_backtests(
    session: AsyncSession = Depends(get_db_session),
):
    """List all backtests."""
    result = await session.execute(
        select(Backtest).order_by(Backtest.created_at.desc())
    )
    return [
        {
            "id": b.id,
            "name": b.name,
            "strategy_id": b.strategy_id,
            "status": b.status.value,
            "total_return": b.total_return,
            "sharpe": b.sharpe_ratio,
            "max_dd": b.max_drawdown,
            "trades": b.total_trades,
        }
        for b in result.scalars().all()
    ]


# ==================== Agent Routes ====================

@router.get("/agents")
async def list_agents():
    """List all agents and their status."""
    return agent_manager.get_agent_statuses()


@router.post("/agents/{agent_id}/start")
async def start_agent(agent_id: str):
    """Start an agent."""
    agent = agent_manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    await agent.start()
    return {"success": True}


@router.post("/agents/{agent_id}/stop")
async def stop_agent(agent_id: str):
    """Stop an agent."""
    agent = agent_manager.get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    await agent.stop()
    return {"success": True}


@router.post("/agents/{agent_id}/pause")
async def pause_agent(agent_id: str):
    """Pause an agent."""
    await agent_manager.pause_agent(agent_id)
    return {"success": True}


@router.post("/agents/{agent_id}/resume")
async def resume_agent(agent_id: str):
    """Resume an agent."""
    await agent_manager.resume_agent(agent_id)
    return {"success": True}


# ==================== Risk Routes ====================

@router.get("/risk/rules")
async def list_risk_rules(
    session: AsyncSession = Depends(get_db_session),
):
    """List all risk rules."""
    result = await session.execute(
        select(RiskRule).where(RiskRule.is_active == True).order_by(RiskRule.priority)
    )
    return result.scalars().all()


@router.post("/risk/rules")
async def create_risk_rule(
    rule: RiskRuleCreate,
    session: AsyncSession = Depends(get_db_session),
):
    """Create a risk rule."""
    db_rule = RiskRule(**rule.model_dump())
    session.add(db_rule)
    await session.commit()
    await session.refresh(db_rule)
    return {"success": True, "rule_id": db_rule.id}


@router.get("/risk/violations")
async def list_risk_violations(
    resolved: Optional[bool] = None,
    session: AsyncSession = Depends(get_db_session),
):
    """List risk violations."""
    query = select(RiskViolation).order_by(RiskViolation.created_at.desc())
    if resolved is not None:
        query = query.where(RiskViolation.is_resolved == resolved)
    query = query.limit(100)
    result = await session.execute(query)
    return result.scalars().all()


@router.post("/risk/kill-switch/activate")
async def activate_kill_switch(reason: str):
    """Activate emergency kill switch."""
    await risk_engine._activate_kill_switch(reason)
    return {"success": True, "message": "Kill switch activated"}


@router.post("/risk/kill-switch/reset")
async def reset_kill_switch(reset_by: str = "manual"):
    """Reset kill switch (manual)."""
    await risk_engine.reset_kill_switch(reset_by)
    return {"success": True, "message": "Kill switch reset"}


@router.get("/risk/status")
async def get_risk_status():
    """Get risk engine status including kill switch and circuit breaker."""
    return risk_engine.get_risk_status()


# ==================== MT5 Routes ====================

@router.post("/mt5/initialize")
async def mt5_initialize(request: MT5InitRequest):
    """Initialize MT5 connection."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    success = MT5Connector().initialize(
        login=request.login,
        password=request.password,
        server=request.server,
        path=request.path,
        timeout=request.timeout,
        portable=request.portable,
    )
    
    if success:
        return {"success": True, "message": "MT5 initialized successfully"}
    else:
        error = mt5.last_error() if MT5_AVAILABLE else "MT5 not available"
        raise HTTPException(status_code=400, detail=f"MT5 initialization failed: {error}")


@router.post("/mt5/shutdown")
async def mt5_shutdown():
    """Shutdown MT5 connection."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    MT5Connector().shutdown()
    return {"success": True, "message": "MT5 shutdown complete"}


@router.get("/mt5/status")
async def mt5_status():
    """Get MT5 connection status."""
    if not MT5_AVAILABLE:
        return {"available": False, "connected": False, "message": "MT5 package not installed"}
    
    connector = MT5Connector()
    connected = connector.is_connected()
    
    if connected:
        account = connector.get_account_info()
        return {
            "available": True,
            "connected": True,
            "account": account,
        }
    else:
        return {"available": True, "connected": False}


@router.get("/mt5/account")
async def mt5_account():
    """Get MT5 account information."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    account = connector.get_account_info()
    if account is None:
        raise HTTPException(status_code=404, detail="Account info not available")
    
    return account


@router.get("/mt5/symbols")
async def mt5_symbols(group: str = "*"):
    """Get available symbols."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    symbols = connector.get_symbols(group)
    return {"symbols": symbols, "count": len(symbols)}


@router.get("/mt5/symbols/{symbol}/info")
async def mt5_symbol_info(symbol: str):
    """Get symbol information."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    info = connector.get_symbol_info(symbol)
    if info is None:
        raise HTTPException(status_code=404, detail="Symbol not found")
    
    return info


@router.get("/mt5/symbols/{symbol}/rates")
async def mt5_symbol_rates(
    symbol: str,
    timeframe: str = "H1",
    count: int = 1000,
    start_pos: int = 0,
):
    """Get historical rates for a symbol."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    # Convert timeframe string to Timeframe enum
    try:
        tf = Timeframe(timeframe)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid timeframe: {timeframe}")
    
    df = connector.get_rates(symbol, tf, count=count, start_pos=start_pos)
    if df is None:
        raise HTTPException(status_code=404, detail="No data available")
    
    # Convert to list of dicts
    rates = []
    for _, row in df.iterrows():
        rates.append({
            "timestamp": row["timestamp"].isoformat(),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
            "spread": float(row.get("spread", 0)),
        })
    
    return {"symbol": symbol, "timeframe": timeframe, "rates": rates, "count": len(rates)}


@router.get("/mt5/symbols/{symbol}/rates/range")
async def mt5_symbol_rates_range(
    symbol: str,
    timeframe: str = "H1",
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
):
    """Get historical rates for a date range."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    if start_date is None:
        start_date = datetime.now(timezone.utc) - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now(timezone.utc)
    
    try:
        tf = Timeframe(timeframe)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid timeframe: {timeframe}")
    
    df = connector.get_rates_range(symbol, tf, start_date, end_date)
    if df is None or df.empty:
        raise HTTPException(status_code=404, detail="No data available")
    
    rates = []
    for _, row in df.iterrows():
        rates.append({
            "timestamp": row["timestamp"].isoformat(),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
            "spread": float(row.get("spread", 0)),
        })
    
    return {"symbol": symbol, "timeframe": timeframe, "rates": rates, "count": len(rates)}


@router.get("/mt5/positions")
async def mt5_positions(symbol: Optional[str] = None):
    """Get open positions."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    positions = connector.get_positions(symbol)
    return {"positions": positions, "count": len(positions)}


@router.get("/mt5/orders")
async def mt5_orders(symbol: Optional[str] = None):
    """Get pending orders."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    orders = connector.get_orders(symbol)
    return {"orders": orders, "count": len(orders)}


@router.post("/mt5/positions/{ticket}/close")
async def mt5_close_position(ticket: int):
    """Close a position by ticket."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    success = connector.close_position(ticket)
    if success:
        return {"success": True, "message": f"Position {ticket} closed"}
    else:
        raise HTTPException(status_code=400, detail="Failed to close position")


@router.post("/mt5/positions/close-all")
async def mt5_close_all_positions(symbol: Optional[str] = None):
    """Close all positions, optionally filtered by symbol."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    closed = connector.close_all_positions(symbol)
    return {"success": True, "closed": closed}


@router.post("/mt5/orders")
async def mt5_place_order(order: MT5OrderRequest):
    """Place a new order."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    # Convert order type string to enum
    try:
        from app.services.mt5_connector import MT5OrderType
        order_type = MT5OrderType(order.order_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid order type: {order.order_type}")
    
    result = connector.place_order(
        symbol=order.symbol,
        order_type=order_type,
        volume=order.volume,
        price=order.price,
        stop_loss=order.stop_loss,
        take_profit=order.take_profit,
        deviation=order.deviation,
        magic=order.magic,
        comment=order.comment,
    )
    
    if result is None:
        raise HTTPException(status_code=400, detail="Order placement failed")
    
    return result


@router.get("/mt5/history/deals")
async def mt5_history_deals(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
):
    """Get history deals."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    if start_date is None:
        start_date = datetime.now(timezone.utc) - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now(timezone.utc)
    
    deals = connector.get_history_deals(start_date, end_date)
    return {"deals": deals, "count": len(deals)}


@router.get("/mt5/history/orders")
async def mt5_history_orders(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
):
    """Get history orders."""
    if not MT5_AVAILABLE:
        raise HTTPException(status_code=503, detail="MetaTrader5 package not available")
    
    connector = MT5Connector()
    if not connector.is_connected():
        raise HTTPException(status_code=400, detail="MT5 not connected")
    
    if start_date is None:
        start_date = datetime.now(timezone.utc) - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now(timezone.utc)
    
    orders = connector.get_history_orders(start_date, end_date)
    return {"orders": orders, "count": len(orders)}


# ==================== Binance Live Trading Routes ====================

@router.post("/binance/initialize")
async def binance_initialize():
    """Initialize Binance live trading connection."""
    from app.agents.live_execution import LiveExecutionAgent
    from app.agents.base import agent_manager

    # Find the live execution agent
    live_agent = None
    for agent in agent_manager.get_all_agents():
        if isinstance(agent, LiveExecutionAgent):
            live_agent = agent
            break

    if not live_agent:
        raise HTTPException(status_code=404, detail="Live execution agent not found")

    if not live_agent.config.get("binance_api_key") or not live_agent.config.get("binance_api_secret"):
        raise HTTPException(status_code=400, detail="Binance API credentials not configured")

    try:
        await live_agent.start()
        return {"success": True, "message": "Binance live execution agent started", "testnet": live_agent.config.get("testnet", True)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to initialize Binance: {str(e)}")


@router.post("/binance/shutdown")
async def binance_shutdown():
    """Stop Binance live trading."""
    from app.agents.live_execution import LiveExecutionAgent
    from app.agents.base import agent_manager

    live_agent = None
    for agent in agent_manager.get_all_agents():
        if isinstance(agent, LiveExecutionAgent):
            live_agent = agent
            break

    if not live_agent:
        raise HTTPException(status_code=404, detail="Live execution agent not found")

    await live_agent.stop()
    return {"success": True, "message": "Binance live execution agent stopped"}


@router.get("/binance/status")
async def binance_status():
    """Get Binance live trading status."""
    from app.agents.live_execution import LiveExecutionAgent
    from app.agents.base import agent_manager

    live_agent = None
    for agent in agent_manager.get_all_agents():
        if isinstance(agent, LiveExecutionAgent):
            live_agent = agent
            break

    if not live_agent:
        return {"configured": False, "running": False, "testnet": True}

    return {
        "configured": bool(live_agent.config.get("binance_api_key")),
        "running": live_agent._running,
        "testnet": live_agent.config.get("testnet", True),
        "symbols": live_agent.config.get("symbols", []),
    }


# ==================== Dashboard Routes ====================

@router.get("/dashboard/summary")
async def get_dashboard_summary():
    """Get dashboard summary data."""
    async with get_db_session() as session:
        # Accounts
        accounts_result = await session.execute(
            select(VirtualAccount).where(VirtualAccount.status == AccountStatus.ACTIVE)
        )
        accounts = accounts_result.scalars().all()

        total_balance = sum(float(a.current_balance) for a in accounts)
        total_equity = sum(float(a.equity) for a in accounts)
        total_drawdown = sum(float(a.current_drawdown) for a in accounts)

        # Agents
        agents = agent_manager.get_all_agents()
        active_agents = sum(1 for a in agents if a.is_running)
        total_agents = len(agents)

        # Recent trades
        trades_result = await session.execute(
            select(Trade).order_by(Trade.executed_at.desc()).limit(10)
        )
        recent_trades = trades_result.scalars().all()

        # Open positions
        positions_result = await session.execute(
            select(Position).where(Position.closed_at == None)
        )
        open_positions = positions_result.scalars().all()

        return {
            "total_balance": total_balance,
            "total_equity": total_equity,
            "total_pnl": total_equity - total_balance,
            "total_drawdown": total_drawdown,
            "active_accounts": len(accounts),
            "active_agents": active_agents,
            "total_agents": total_agents,
            "open_positions": len(open_positions),
            "recent_trades": [
                {
                    "symbol": t.symbol,
                    "side": t.side,
                    "quantity": float(t.quantity),
                    "price": float(t.price),
                    "pnl": float(t.pnl),
                    "time": t.executed_at.isoformat(),
                }
                for t in recent_trades
            ],
            "kill_switch_active": risk_engine.kill_switch_active,
        }


@router.get("/dashboard/equity-curve/{account_id}")
async def get_equity_curve(
    account_id: int,
    days: int = 30,
    session: AsyncSession = Depends(get_db_session),
):
    """Get equity curve for account."""
    from datetime import timedelta
    start = datetime.now(timezone.utc) - timedelta(days=days)

    result = await session.execute(
        select(EquityCurvePoint).where(
            and_(
                EquityCurvePoint.account_id == account_id,
                EquityCurvePoint.timestamp >= start,
            )
        ).order_by(EquityCurvePoint.timestamp)
    )
    points = result.scalars().all()

    return [
        {
            "timestamp": p.timestamp.isoformat(),
            "balance": float(p.balance),
            "equity": float(p.equity),
            "drawdown": float(p.drawdown),
            "drawdown_pct": p.drawdown_pct,
        }
        for p in points
    ]


# ==================== WebSocket ====================

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass


manager = ConnectionManager()


async def verify_ws_token(token: str) -> Optional[dict]:
    """Verify JWT token for WebSocket authentication."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm] if hasattr(settings, 'jwt_algorithm') else ["HS256"]
        )
        return payload
    except JWTError:
        return None


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None)
):
    # Verify JWT token
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    payload = await verify_ws_token(token)
    if not payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    
    # Token is valid, connect
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            # Handle incoming messages
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)


async def broadcast_update(message: dict):
    """Broadcast update to all connected clients."""
    await manager.broadcast(message)