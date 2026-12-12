"""NinjaTrader 8 connector for data ingestion and order execution."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import httpx
import structlog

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
from sqlalchemy.dialects.sqlite import JSON as SQLiteJSON
import structlog

logger = structlog.get_logger(__name__)
settings = get_settings()


class NT8OrderSide(str, Enum):
    BUY = "Buy"
    SELL = "Sell"


class NT8OrderType(str, Enum):
    MARKET = "Market"
    LIMIT = "Limit"
    STOP = "Stop"
    STOP_LIMIT = "Stop Limit"


class NT8OrderStatus(str, Enum):
    WORKING = "Working"
    FILLED = "Filled"
    CANCELLED = "Cancelled"
    REJECTED = "Rejected"
    PENDING = "Pending"


@dataclass
class NT8Order:
    order_id: str
    symbol: str
    side: str
    type: str
    quantity: Decimal
    price: Optional[Decimal]
    stop_price: Optional[Decimal]
    status: str
    filled_qty: Decimal
    avg_fill_price: Optional[Decimal]
    timestamp: int


@dataclass
class NT8AccountInfo:
    account_name: str
    account_type: str
    balance: Decimal
    equity: Decimal
    available: Decimal
    margin_used: Decimal
    currency: str


class NinjaTraderConnector:
    """NinjaTrader 8 connector via HTTP API (NT8 REST API or Signal Center)."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 9000,
        api_key: Optional[str] = None,
    ):
        self.host = host
        self.port = port
        self.api_key = api_key
        self.base_url = f"http://{host}:{port}"
        self.client: Optional[httpx.AsyncClient] = None
        self._connected = False

    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    def _get_headers(self) -> Dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        return headers

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
    ) -> Dict:
        if not self.client:
            raise RuntimeError("Client not initialized")
        url = f"{self.base_url}{endpoint}"
        response = await self.client.request(
            method=method,
            url=url,
            params=params,
            json=json_data,
            headers=self._get_headers(),
        )
        if response.status_code != 200:
            raise NinjaTraderAPIError(response.status_code, response.text)
        return response.json()

    async def ping(self) -> bool:
        try:
            await self._request("GET", "/ping")
            self._connected = True
            return True
        except Exception:
            self._connected = False
            return False

    async def is_connected(self) -> bool:
        return self._connected

    async def get_symbols(self) -> List[str]:
        data = await self._request("GET", "/symbols")
        return data.get("symbols", [])

    async def get_symbol_info(self, symbol: str) -> Dict:
        return await self._request("GET", f"/symbols/{symbol.upper()}")

    async def get_bars(
        self,
        symbol: str,
        timeframe: Timeframe,
        count: int = 1000,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> List[Dict]:
        params = {
            "symbol": symbol.upper(),
            "interval": self._tf_to_nt(timeframe),
            "count": count,
        }
        if start_date:
            params["startDate"] = start_date.isoformat()
        if end_date:
            params["endDate"] = end_date.isoformat()
        data = await self._request("GET", "/bars", params=params)
        return data.get("bars", [])

    async def get_tick(self, symbol: str) -> Dict:
        return await self._request("GET", f"/tick/{symbol.upper()}")

    async def place_order(
        self,
        symbol: str,
        side: NT8OrderSide,
        order_type: NT8OrderType,
        quantity: float,
        price: Optional[float] = None,
        stop_price: Optional[float] = None,
        strategy_name: str = "TradingCommandCenter",
    ) -> Dict:
        payload = {
            "symbol": symbol.upper(),
            "side": side.value,
            "type": order_type.value,
            "quantity": quantity,
            "strategy": strategy_name,
        }
        if price is not None:
            payload["price"] = price
        if stop_price is not None:
            payload["stopPrice"] = stop_price
        return await self._request("POST", "/orders", json_data=payload)

    async def cancel_order(self, order_id: str) -> Dict:
        return await self._request("DELETE", f"/orders/{order_id}")

    async def get_orders(self) -> List[Dict]:
        data = await self._request("GET", "/orders")
        return data.get("orders", [])

    async def get_positions(self) -> List[Dict]:
        data = await self._request("GET", "/positions")
        return data.get("positions", [])

    async def close_position(self, symbol: str) -> Dict:
        return await self._request("POST", f"/positions/{symbol.upper()}/close")

    async def get_account(self) -> NT8AccountInfo:
        data = await self._request("GET", "/account")
        return NT8AccountInfo(**data)

    def _tf_to_nt(self, timeframe: Timeframe) -> str:
        mapping = {
            Timeframe.MINUTE_1: "1",
            Timeframe.MINUTE_5: "5",
            Timeframe.MINUTE_15: "15",
            Timeframe.MINUTE_30: "30",
            Timeframe.HOUR_1: "60",
            Timeframe.HOUR_4: "240",
            Timeframe.DAY_1: "D",
            Timeframe.WEEK_1: "W",
            Timeframe.MONTH_1: "M",
        }
        return mapping.get(timeframe, "60")


class NinjaTraderAPIError(Exception):
    def __init__(self, code: int, msg: str):
        self.code = code
        self.msg = msg
        super().__init__(f"NinjaTrader API Error {code}: {msg}")


class NinjaTraderDataAdapter(DataAdapter):
    """NT8 data adapter for historical data ingestion."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 9000,
        api_key: Optional[str] = None,
    ):
        super().__init__("ninjatrader8")
        self.connector = NinjaTraderConnector(host=host, port=port, api_key=api_key)

    def normalize_symbol(self, symbol: str) -> str:
        return symbol.upper()

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        if not self.connector.is_connected():
            if not await self.connector.ping():
                raise RuntimeError("Failed to connect to NinjaTrader 8")
        bars = await self.connector.get_bars(
            symbol=symbol,
            timeframe=timeframe,
            count=2000,
            start_date=start_date,
            end_date=end_date,
        )
        records = []
        for bar in bars:
            records.append({
                "timestamp": datetime.fromisoformat(bar["time"]),
                "open": Decimal(str(bar["open"])),
                "high": Decimal(str(bar["high"])),
                "low": Decimal(str(bar["low"])),
                "close": Decimal(str(bar["close"])),
                "volume": Decimal(str(bar.get("volume", 0))),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            })
        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        if not self.connector.is_connected():
            if not await self.connector.ping():
                return []
        symbols = await self.connector.get_symbols()
        query = query.upper()
        results = []
        for sym in symbols[:100]:
            if query in sym:
                try:
                    info = await self.connector.get_symbol_info(sym)
                    results.append({
                        "symbol": sym,
                        "description": info.get("description", ""),
                        "base_asset": info.get("baseAsset", ""),
                        "quote_asset": info.get("quoteAsset", ""),
                        "tick_size": info.get("tickSize", 0.01),
                        "min_qty": info.get("minQty", 1),
                    })
                except Exception:
                    continue
        return results


class NinjaTraderAPIError(Exception):
    pass