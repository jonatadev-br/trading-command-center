"""MetaTrader 5 connector for data ingestion and live trading."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from dataclasses import dataclass
from pathlib import Path

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    MT5_AVAILABLE = False
    mt5 = None

import pandas as pd
from app.core.config import get_settings
from app.models import (
    Instrument,
    OHLCVData,
    AssetClass,
    Exchange,
    Timeframe,
    OrderSide,
    OrderType,
    OrderStatus,
    PositionSide,
    SignalType,
    SignalStrength,
)
from app.core.database import get_db_session
from app.services.data_ingestion import DataAdapter
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
import structlog

logger = structlog.get_logger(__name__)
settings = get_settings()


class MT5Timeframe(str, Enum):
    """MT5 timeframe constants."""
    M1 = "M1"
    M2 = "M2"
    M3 = "M3"
    M4 = "M4"
    M5 = "M5"
    M6 = "M6"
    M10 = "M10"
    M12 = "M12"
    M15 = "M15"
    M20 = "M20"
    M30 = "M30"
    H1 = "H1"
    H2 = "H2"
    H3 = "H3"
    H4 = "H4"
    H6 = "H6"
    H8 = "H8"
    H12 = "H12"
    D1 = "D1"
    W1 = "W1"
    MN1 = "MN1"


class MT5OrderType(str, Enum):
    """MT5 order types."""
    BUY = "buy"
    SELL = "sell"
    BUY_LIMIT = "buy_limit"
    SELL_LIMIT = "sell_limit"
    BUY_STOP = "buy_stop"
    SELL_STOP = "sell_stop"
    BUY_STOP_LIMIT = "buy_stop_limit"
    SELL_STOP_LIMIT = "sell_stop_limit"


class MT5PositionType(str, Enum):
    """MT5 position types."""
    BUY = "buy"
    SELL = "sell"


# Timeframe mapping from internal to MT5
TIMEFRAME_TO_MT5 = {
    Timeframe.MINUTE_1: mt5.TIMEFRAME_M1 if MT5_AVAILABLE else "M1",
    Timeframe.MINUTE_2: mt5.TIMEFRAME_M2 if MT5_AVAILABLE else "M2",
    Timeframe.MINUTE_3: mt5.TIMEFRAME_M3 if MT5_AVAILABLE else "M3",
    Timeframe.MINUTE_4: mt5.TIMEFRAME_M4 if MT5_AVAILABLE else "M4",
    Timeframe.MINUTE_5: mt5.TIMEFRAME_M5 if MT5_AVAILABLE else "M5",
    Timeframe.MINUTE_15: mt5.TIMEFRAME_M15 if MT5_AVAILABLE else "M15",
    Timeframe.MINUTE_30: mt5.TIMEFRAME_M30 if MT5_AVAILABLE else "M30",
    Timeframe.HOUR_1: mt5.TIMEFRAME_H1 if MT5_AVAILABLE else "H1",
    Timeframe.HOUR_4: mt5.TIMEFRAME_H4 if MT5_AVAILABLE else "H4",
    Timeframe.HOUR_12: mt5.TIMEFRAME_H12 if MT5_AVAILABLE else "H12",
    Timeframe.DAY_1: mt5.TIMEFRAME_D1 if MT5_AVAILABLE else "D1",
    Timeframe.WEEK_1: mt5.TIMEFRAME_W1 if MT5_AVAILABLE else "W1",
    Timeframe.MONTH_1: mt5.TIMEFRAME_MN1 if MT5_AVAILABLE else "MN1",
}

# Reverse mapping
MT5_TO_TIMEFRAME = {v: k for k, v in TIMEFRAME_TO_MT5.items() if MT5_AVAILABLE}


@dataclass
class MT5SymbolInfo:
    """MT5 symbol information."""
    name: str
    description: str
    currency_base: str
    currency_profit: str
    currency_margin: str
    digits: int
    spread: int
    spread_float: bool
    ticks_bookdepth: int
    trade_mode: int
    trade_deal_mode: int
    min_lot: float
    max_lot: float
    lot_step: float
    margin_initial: float
    margin_maintenance: float
    session_volume: int
    session_turnover: float
    session_interest: int
    session_buy_orders: int
    session_sell_orders: int
    session_price_limit_min: float
    session_price_limit_max: float
    session_price_settlement: float
    session_price_open: float
    session_price_high: float
    session_price_low: float
    session_price_close: float
    session_aw: int
    session_price_change: float
    session_price_change_percent: float
    margin_hedged: float
    price_change: float
    price_change_percent: float
    price_theoretical: float
    price_greeks_delta: float
    price_greeks_theta: float
    price_greeks_gamma: float
    price_greeks_vega: float
    price_greeks_rho: float
    price_greeks_omega: float
    volume_min: float
    volume_max: float
    volume_step: float
    volume_limit: float
    swap_mode: int
    swap_rollover3days: int
    margin_long: float
    margin_short: float
    margin_stop: float
    margin_limit: float
    margin_stopout: float
    trade_stops_level: int
    trade_freeze_level: int
    trade_expiration_mode: int
    trade_filling_mode: int
    trade_expert_mode: int
    calculation_mode: int
    chart_mode: int
    chart_mode_time: int
    chart_mode_price: int
    chart_mode_spread: int
    chart_mode_ticks: int
    chart_mode_volume: int
    chart_mode_open: int
    chart_mode_high: int
    chart_mode_low: int
    chart_mode_close: int
    chart_mode_volume_real: int
    chart_mode_spread_historical: int
    chart_mode_session_volume: int
    chart_mode_session_turnover: int
    chart_mode_session_interest: int
    chart_mode_session_buy_orders: int
    chart_mode_session_sell_orders: int
    chart_mode_session_price_limit_min: int
    chart_mode_session_price_limit_max: int
    chart_mode_session_price_settlement: int
    chart_mode_session_price_open: int
    chart_mode_session_price_high: int
    chart_mode_session_price_low: int
    chart_mode_session_price_close: int
    chart_mode_session_aw: int
    chart_mode_session_price_change: int
    chart_mode_session_price_change_percent: int


class MT5Connector:
    """MetaTrader 5 connector for data and trading operations."""
    
    def __init__(self):
        self._initialized = False
        self._login = None
        self._server = None
        self._connected = False
    
    def initialize(
        self,
        login: Optional[int] = None,
        password: Optional[str] = None,
        server: Optional[str] = None,
        path: Optional[str] = None,
        timeout: int = 60000,
        portable: bool = False,
    ) -> bool:
        """Initialize MT5 terminal connection."""
        if not MT5_AVAILABLE:
            logger.warning("MetaTrader5 package not available")
            return False
        
        # Use settings if not provided
        if login is None:
            login = settings.mt5_login
        if password is None:
            password = settings.mt5_password
        if server is None:
            server = settings.mt5_server
        if path is None:
            path = settings.mt5_path
        
        init_params = {
            "login": login,
            "password": password,
            "server": server,
            "path": path,
            "timeout": timeout,
            "portable": portable,
        }
        
        # Remove None values
        init_params = {k: v for k, v in init_params.items() if v is not None}
        
        self._initialized = mt5.initialize(**init_params)
        
        if self._initialized:
            self._connected = True
            self._login = login
            self._server = server
            logger.info("MT5 initialized successfully", login=login, server=server)
            
            # Get terminal info
            terminal_info = mt5.terminal_info()
            if terminal_info:
                logger.info("MT5 terminal info", 
                    name=terminal_info.name,
                    build=terminal_info.build,
                    version=terminal_info.version,
                    connected=terminal_info.connected)
        else:
            error = mt5.last_error()
            logger.error("MT5 initialization failed", error=error)
            self._connected = False
        
        return self._initialized
    
    def shutdown(self):
        """Shutdown MT5 connection."""
        if MT5_AVAILABLE and self._initialized:
            mt5.shutdown()
            self._initialized = False
            self._connected = False
            logger.info("MT5 shutdown complete")
    
    def is_connected(self) -> bool:
        """Check if MT5 is connected."""
        if not MT5_AVAILABLE or not self._initialized:
            return False
        # Check terminal connection
        terminal_info = mt5.terminal_info()
        return terminal_info is not None and terminal_info.connected
    
    def get_account_info(self) -> Optional[Dict]:
        """Get account information."""
        if not self.is_connected():
            return None
        
        account_info = mt5.account_info()
        if account_info is None:
            return None
        
        return {
            "login": account_info.login,
            "trade_mode": account_info.trade_mode,
            "leverage": account_info.leverage,
            "limit_orders": account_info.limit_orders,
            "margin_so_mode": account_info.margin_so_mode,
            "trade_allowed": account_info.trade_allowed,
            "trade_expert": account_info.trade_expert,
            "margin_mode": account_info.margin_mode,
            "currency_digits": account_info.currency_digits,
            "fifo_close": account_info.fifo_close,
            "balance": account_info.balance,
            "credit": account_info.credit,
            "profit": account_info.profit,
            "equity": account_info.equity,
            "margin": account_info.margin,
            "margin_free": account_info.margin_free,
            "margin_level": account_info.margin_level,
            "margin_so_call": account_info.margin_so_call,
            "margin_so_so": account_info.margin_so_so,
            "margin_initial": account_info.margin_initial,
            "margin_maintenance": account_info.margin_maintenance,
            "assets": account_info.assets,
            "liabilities": account_info.liabilities,
            "commission_blocked": account_info.commission_blocked,
            "name": account_info.name,
            "server": account_info.server,
            "currency": account_info.currency,
            "company": account_info.company,
        }
    
    def get_symbol_info(self, symbol: str) -> Optional[Dict]:
        """Get symbol information."""
        if not self.is_connected():
            return None
        
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None:
            return None
        
        return {
            "name": symbol_info.name,
            "description": symbol_info.description,
            "currency_base": symbol_info.currency_base,
            "currency_profit": symbol_info.currency_profit,
            "currency_margin": symbol_info.currency_margin,
            "digits": symbol_info.digits,
            "spread": symbol_info.spread,
            "spread_float": symbol_info.spread_float,
            "ticks_bookdepth": symbol_info.ticks_bookdepth,
            "trade_mode": symbol_info.trade_mode,
            "min_lot": symbol_info.volume_min,
            "max_lot": symbol_info.volume_max,
            "lot_step": symbol_info.volume_step,
            "volume_limit": symbol_info.volume_limit,
            "swap_long": symbol_info.swap_long,
            "swap_short": symbol_info.swap_short,
            "margin_initial": symbol_info.margin_initial,
            "margin_maintenance": symbol_info.margin_maintenance,
            "session_volume": symbol_info.session_volume,
            "session_turnover": symbol_info.session_turnover,
            "session_interest": symbol_info.session_interest,
            "session_buy_orders": symbol_info.session_buy_orders,
            "session_sell_orders": symbol_info.session_sell_orders,
            "session_price_limit_min": symbol_info.session_price_limit_min,
            "session_price_limit_max": symbol_info.session_price_limit_max,
            "session_price_settlement": symbol_info.session_price_settlement,
            "session_price_open": symbol_info.session_price_open,
            "session_price_high": symbol_info.session_price_high,
            "session_price_low": symbol_info.session_price_low,
            "session_price_close": symbol_info.session_price_close,
        }
    
    def get_symbols(self, group: str = "*") -> List[str]:
        """Get list of available symbols."""
        if not self.is_connected():
            return []
        
        symbols = mt5.symbols_get(group=group)
        if symbols is None:
            return []
        
        return [s.name for s in symbols]
    
    def get_rates(
        self,
        symbol: str,
        timeframe: Timeframe,
        count: int = 1000,
        start_pos: int = 0,
    ) -> Optional[pd.DataFrame]:
        """Get historical rates from MT5."""
        if not self.is_connected():
            return None
        
        mt5_tf = TIMEFRAME_TO_MT5.get(timeframe)
        if not mt5_tf:
            logger.error("Unsupported timeframe", timeframe=timeframe)
            return None
        
        rates = mt5.copy_rates_from_pos(symbol, mt5_tf, start_pos, count)
        if rates is None:
            error = mt5.last_error()
            logger.error("Failed to get rates", symbol=symbol, timeframe=timeframe, error=error)
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s', utc=True)
        df.rename(columns={
            'time': 'timestamp',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'close',
            'tick_volume': 'volume',
            'spread': 'spread',
            'real_volume': 'real_volume',
        }, inplace=True)
        
        return df
    
    def get_rates_range(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
    ) -> Optional[pd.DataFrame]:
        """Get historical rates for a date range."""
        if not self.is_connected():
            return None
        
        mt5_tf = TIMEFRAME_TO_MT5.get(timeframe)
        if not mt5_tf:
            return None
        
        rates = mt5.copy_rates_range(symbol, mt5_tf, start_date, end_date)
        if rates is None:
            return None
        
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s', utc=True)
        df.rename(columns={
            'time': 'timestamp',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'close',
            'tick_volume': 'volume',
            'spread': 'spread',
            'real_volume': 'real_volume',
        }, inplace=True)
        
        return df
    
    def get_ticks(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        count: int = 1000,
    ) -> Optional[pd.DataFrame]:
        """Get tick data."""
        if not self.is_connected():
            return None
        
        ticks = mt5.copy_ticks_range(symbol, start_date, end_date, count, mt5.COPY_TICKS_ALL)
        if ticks is None:
            return None
        
        df = pd.DataFrame(ticks)
        df['time'] = pd.to_datetime(df['time'], unit='s', utc=True)
        df.rename(columns={
            'time': 'timestamp',
            'bid': 'bid',
            'ask': 'ask',
            'last': 'last',
            'volume': 'volume',
            'flags': 'flags',
        }, inplace=True)
        
        return df
    
    # Trading operations
    def place_order(
        self,
        symbol: str,
        order_type: MT5OrderType,
        volume: float,
        price: Optional[float] = None,
        stop_loss: Optional[float] = None,
        take_profit: Optional[float] = None,
        deviation: int = 20,
        magic: int = 0,
        comment: str = "",
    ) -> Optional[Dict]:
        """Place an order."""
        if not self.is_connected():
            return None
        
        # Prepare request
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": self._get_mt5_order_type(order_type),
            "deviation": deviation,
            "magic": magic,
            "comment": comment,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        if price is not None:
            request["price"] = price
        
        if stop_loss is not None:
            request["sl"] = stop_loss
        
        if take_profit is not None:
            request["tp"] = take_profit
        
        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            error = mt5.last_error() if result is None else (result.retcode, result.comment)
            logger.error("Order failed", error=error)
            return None
        
        return {
            "retcode": result.retcode,
            "deal": result.deal,
            "order": result.order,
            "volume": result.volume,
            "price": result.price,
            "bid": result.bid,
            "ask": result.ask,
            "comment": result.comment,
            "request_id": result.request_id,
        }
    
    def _get_mt5_order_type(self, order_type: MT5OrderType) -> int:
        """Convert internal order type to MT5."""
        mapping = {
            MT5OrderType.BUY: mt5.ORDER_TYPE_BUY,
            MT5OrderType.SELL: mt5.ORDER_TYPE_SELL,
            MT5OrderType.BUY_LIMIT: mt5.ORDER_TYPE_BUY_LIMIT,
            MT5OrderType.SELL_LIMIT: mt5.ORDER_TYPE_SELL_LIMIT,
            MT5OrderType.BUY_STOP: mt5.ORDER_TYPE_BUY_STOP,
            MT5OrderType.SELL_STOP: mt5.ORDER_TYPE_SELL_STOP,
            MT5OrderType.BUY_STOP_LIMIT: mt5.ORDER_TYPE_BUY_STOP_LIMIT,
            MT5OrderType.SELL_STOP_LIMIT: mt5.ORDER_TYPE_SELL_STOP_LIMIT,
        }
        return mapping.get(order_type, mt5.ORDER_TYPE_BUY)
    
    def close_position(self, ticket: int) -> bool:
        """Close a position by ticket."""
        if not self.is_connected():
            return False
        
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return False
        
        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY,
            "position": pos.ticket,
            "deviation": 20,
            "magic": pos.magic,
            "comment": "Close by bot",
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        return result is not None and result.retcode == mt5.TRADE_RETCODE_DONE
    
    def close_all_positions(self, symbol: Optional[str] = None) -> int:
        """Close all positions, optionally filtered by symbol."""
        if not self.is_connected():
            return 0
        
        positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        if not positions:
            return 0
        
        closed = 0
        for pos in positions:
            if self.close_position(pos.ticket):
                closed += 1
        
        return closed
    
    def get_positions(self, symbol: Optional[str] = None) -> List[Dict]:
        """Get open positions."""
        if not self.is_connected():
            return []
        
        positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        if not positions:
            return []
        
        result = []
        for pos in positions:
            result.append({
                "ticket": pos.ticket,
                "symbol": pos.symbol,
                "type": "buy" if pos.type == mt5.POSITION_TYPE_BUY else "sell",
                "volume": pos.volume,
                "price_open": pos.price_open,
                "price_current": pos.price_current,
                "sl": pos.sl,
                "tp": pos.tp,
                "profit": pos.profit,
                "swap": pos.swap,
                "commission": pos.commission,
                "magic": pos.magic,
                "comment": pos.comment,
                "time": datetime.fromtimestamp(pos.time, tz=timezone.utc),
                "time_update": datetime.fromtimestamp(pos.time_update, tz=timezone.utc) if pos.time_update > 0 else None,
            })
        
        return result
    
    def get_orders(self, symbol: Optional[str] = None) -> List[Dict]:
        """Get pending orders."""
        if not self.is_connected():
            return []
        
        orders = mt5.orders_get(symbol=symbol) if symbol else mt5.orders_get()
        if not orders:
            return []
        
        result = []
        for order in orders:
            result.append({
                "ticket": order.ticket,
                "symbol": order.symbol,
                "type": self._get_order_type_str(order.type),
                "volume": order.volume_initial,
                "volume_current": order.volume_current,
                "price_open": order.price_open,
                "price_current": order.price_current,
                "sl": order.sl,
                "tp": order.tp,
                "price_stoplimit": order.price_stoplimit,
                "magic": order.magic,
                "comment": order.comment,
                "time_setup": datetime.fromtimestamp(order.time_setup, tz=timezone.utc),
                "time_expiration": datetime.fromtimestamp(order.time_expiration, tz=timezone.utc) if order.time_expiration > 0 else None,
                "state": self._get_order_state_str(order.state),
            })
        
        return result
    
    def _get_order_type_str(self, order_type: int) -> str:
        """Convert MT5 order type to string."""
        mapping = {
            mt5.ORDER_TYPE_BUY: "buy",
            mt5.ORDER_TYPE_SELL: "sell",
            mt5.ORDER_TYPE_BUY_LIMIT: "buy_limit",
            mt5.ORDER_TYPE_SELL_LIMIT: "sell_limit",
            mt5.ORDER_TYPE_BUY_STOP: "buy_stop",
            mt5.ORDER_TYPE_SELL_STOP: "sell_stop",
            mt5.ORDER_TYPE_BUY_STOP_LIMIT: "buy_stop_limit",
            mt5.ORDER_TYPE_SELL_STOP_LIMIT: "sell_stop_limit",
        }
        return mapping.get(order_type, "unknown")
    
    def _get_order_state_str(self, state: int) -> str:
        """Convert MT5 order state to string."""
        mapping = {
            mt5.ORDER_STATE_STARTED: "started",
            mt5.ORDER_STATE_PLACED: "placed",
            mt5.ORDER_STATE_CANCELED: "canceled",
            mt5.ORDER_STATE_PARTIAL: "partial",
            mt5.ORDER_STATE_REJECTED: "rejected",
            mt5.ORDER_STATE_EXPIRED: "expired",
        }
        return mapping.get(state, "unknown")
    
    def get_history_deals(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """Get history deals."""
        if not self.is_connected():
            return []
        
        deals = mt5.history_deals_get(start_date, end_date)
        if not deals:
            return []
        
        result = []
        for deal in deals:
            result.append({
                "ticket": deal.ticket,
                "order": deal.order,
                "symbol": deal.symbol,
                "type": "buy" if deal.type == mt5.DEAL_TYPE_BUY else "sell",
                "volume": deal.volume,
                "price": deal.price,
                "profit": deal.profit,
                "swap": deal.swap,
                "commission": deal.commission,
                "fee": deal.fee,
                "magic": deal.magic,
                "comment": deal.comment,
                "time": datetime.fromtimestamp(deal.time, tz=timezone.utc),
            })
        
        return result
    
    def get_history_orders(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """Get history orders."""
        if not self.is_connected():
            return []
        
        orders = mt5.history_orders_get(start_date, end_date)
        if not orders:
            return []
        
        result = []
        for order in orders:
            result.append({
                "ticket": order.ticket,
                "symbol": order.symbol,
                "type": self._get_order_type_str(order.type),
                "volume": order.volume_initial,
                "volume_current": order.volume_current,
                "price_open": order.price_open,
                "sl": order.sl,
                "tp": order.tp,
                "magic": order.magic,
                "comment": order.comment,
                "time_setup": datetime.fromtimestamp(order.time_setup, tz=timezone.utc),
                "time_done": datetime.fromtimestamp(order.time_done, tz=timezone.utc),
                "state": self._get_order_state_str(order.state),
            })
        
        return result


class MT5DataAdapter(DataAdapter):
    """MT5 data adapter for historical data ingestion."""
    
    def __init__(self, connector: Optional[MT5Connector] = None):
        super().__init__("metatrader5")
        self.connector = connector or MT5Connector()
    
    def normalize_symbol(self, symbol: str) -> str:
        """MT5 uses standard symbol format."""
        return symbol.upper()
    
    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Fetch OHLCV data from MT5."""
        if not MT5_AVAILABLE:
            raise RuntimeError("MetaTrader5 package not available")
        
        # Initialize connector if needed
        if not self.connector.is_connected():
            if not self.connector.initialize():
                raise RuntimeError("Failed to initialize MT5 connector")
        
        # Get rates
        df = self.connector.get_rates_range(symbol, timeframe, start_date, end_date)
        if df is None or df.empty:
            return []
        
        records = []
        for _, row in df.iterrows():
            records.append({
                "timestamp": row["timestamp"].to_pydatetime(),
                "open": Decimal(str(row["open"])),
                "high": Decimal(str(row["high"])),
                "low": Decimal(str(row["low"])),
                "close": Decimal(str(row["close"])),
                "volume": Decimal(str(row.get("volume", 0))),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            })
        
        return records
    
    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Search for instruments in MT5."""
        if not self.connector.is_connected():
            if not self.connector.initialize():
                return []
        
        symbols = self.connector.get_symbols(f"*{query.upper()}*")
        results = []
        for sym in symbols[:50]:
            info = self.connector.get_symbol_info(sym)
            if info:
                results.append({
                    "symbol": sym,
                    "description": info.get("description", ""),
                    "currency_base": info.get("currency_base", ""),
                    "currency_profit": info.get("currency_profit", ""),
                    "digits": info.get("digits", 5),
                    "spread": info.get("spread", 0),
                    "trade_mode": info.get("trade_mode", 0),
                    "min_lot": info.get("min_lot", 0.01),
                    "max_lot": info.get("max_lot", 100.0),
                    "lot_step": info.get("lot_step", 0.01),
                })
        return results


# Global MT5 connector instance
mt5_connector = MT5Connector()


async def initialize_mt5() -> bool:
    """Initialize MT5 connector from settings."""
    if not MT5_AVAILABLE:
        logger.warning("MetaTrader5 not available, skipping initialization")
        return False
    
    settings = get_settings()
    if not settings.mt5_enabled:
        logger.info("MT5 disabled in settings")
        return False
    
    return mt5_connector.initialize(
        login=settings.mt5_login,
        password=settings.mt5_password,
        server=settings.mt5_server,
        path=settings.mt5_path,
    )


async def shutdown_mt5():
    """Shutdown MT5 connector."""
    mt5_connector.shutdown()