"""Bybit exchange connector for crypto trading."""

import asyncio
import hmac
import hashlib
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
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


class BybitOrderSide(str, Enum):
    BUY = "Buy"
    SELL = "Sell"


class BybitOrderType(str, Enum):
    MARKET = "Market"
    LIMIT = "Limit"


class BybitOrderStatus(str, Enum):
    CREATED = "Created"
    NEW = "New"
    REJECTED = "Rejected"
    PARTIALLY_FILLED = "PartiallyFilled"
    FILLED = "Filled"
    CANCELLED = "Cancelled"
    PENDING_CANCEL = "PendingCancel"


@dataclass
class BybitOrder:
    order_id: str
    symbol: str
    side: str
    type: str
    qty: str
    price: str
    status: str
    time_in_force: str
    order_link_id: str
    created_time: int
    updated_time: int
    cum_exec_qty: str
    cum_exec_value: str
    avg_price: str
    last_exec_price: str
    last_exec_qty: str
    stop_order_type: Optional[str] = None
    trigger_price: Optional[str] = None
    reduce_only: bool = False
    close_on_trigger: bool = False


@dataclass
class BybitAccountInfo:
    member_id: str
    user_id: str
    email: str
    account_type: str
    is_sub_account: bool


class BybitConnector:
    """Bybit exchange connector via REST API."""

    TESTNET_URL = "https://api-testnet.bybit.com"
    MAINNET_URL = "https://api.bybit.com"

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        testnet: bool = True,
        recv_window: int = 5000,
    ):
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.base_url = self.TESTNET_URL if testnet else self.MAINNET_URL
        self.recv_window = recv_window
        self.client: Optional[httpx.AsyncClient] = None
        self._connected = False

    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    def _sign_params(self, params: Dict) -> str:
        query_string = "&".join([f"{k}={v}" for k, v in sorted(params.items())])
        signature = hmac.new(
            self.api_secret,
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def _get_headers(self) -> Dict:
        return {
            "X-BAPI-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        body: Optional[Dict] = None,
        signed: bool = False,
    ) -> Dict:
        if not self.client:
            raise RuntimeError("Client not initialized")
        url = f"{self.base_url}{endpoint}"

        if signed:
            timestamp = int(time.time() * 1000)
            params = params or {}
            params["api_key"] = self.api_key
            params["timestamp"] = timestamp
            params["recv_window"] = self.recv_window
            signature = self._sign_params(params)
            params["sign"] = signature

        response = await self.client.request(
            method=method,
            url=url,
            params=params if method == "GET" else None,
            json=body if method == "POST" else None,
            headers=self._get_headers(),
        )
        if response.status_code != 200:
            raise BybitAPIError(response.status_code, response.text)
        data = response.json()
        if data.get("retCode") != 0:
            raise BybitAPIError(data.get("retCode"), data.get("retMsg", "Unknown error"))
        return data.get("result", {})

    async def is_connected(self) -> bool:
        try:
            await self.get_server_time()
            self._connected = True
            return True
        except Exception:
            self._connected = False
            return False

    async def get_server_time(self) -> int:
        data = await self._request("GET", "/v5/market/time")
        return int(data["timeSecond"]) * 1000

    async def get_symbols(self, category: str = "spot") -> List[str]:
        data = await self._request("GET", "/v5/market/symbols", params={"category": category})
        return [s["symbol"] for s in data.get("list", []) if s.get("status") == "Trading"]

    async def get_symbol_info(self, symbol: str) -> Dict:
        data = await self._request(
            "GET", "/v5/market/instruments-info", params={"symbol": symbol.upper(), "category": "spot"}
        )
        items = data.get("list", [])
        return items[0] if items else {}

    async def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 1000,
        start: Optional[int] = None,
        end: Optional[int] = None,
    ) -> List[Dict]:
        params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
        if start:
            params["start"] = start
        if end:
            params["end"] = end
        data = await self._request("GET", "/v5/market/kline", params=params)
        return data.get("list", [])

    async def get_ticker(self, symbol: str) -> Dict:
        data = await self._request("GET", "/v5/market/tickers", params={"symbol": symbol.upper(), "category": "spot"})
        items = data.get("list", [])
        return items[0] if items else {}

    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        qty: str,
        price: Optional[str] = None,
        time_in_force: str = "GTC",
        order_link_id: Optional[str] = None,
        stop_loss_price: Optional[str] = None,
        take_profit_price: Optional[str] = None,
    ) -> BybitOrder:
        body = {
            "symbol": symbol.upper(),
            "category": "spot",
            "side": side,
            "orderType": order_type,
            "qty": qty,
            "timeInForce": time_in_force,
            "orderLinkId": order_link_id or f"tcc_{int(time.time() * 1000)}",
        }
        if price is not None:
            body["price"] = price
        if stop_loss_price is not None:
            body["stopLossPrice"] = stop_loss_price
        if take_profit_price is not None:
            body["takeProfitPrice"] = take_profit_price

        data = await self._request("POST", "/v5/order/create", body=body, signed=True)
        order_data = data.get("list", [{}])[0]
        return BybitOrder(**order_data)

    async def cancel_order(self, symbol: str, order_id: Optional[str] = None, order_link_id: Optional[str] = None) -> BybitOrder:
        body = {"symbol": symbol.upper(), "category": "spot"}
        if order_id:
            body["orderId"] = order_id
        if order_link_id:
            body["orderLinkId"] = order_link_id
        data = await self._request("POST", "/v5/order/cancel", body=body, signed=True)
        return BybitOrder(**data.get("list", [{}])[0])

    async def cancel_all_orders(self, symbol: str) -> List[BybitOrder]:
        body = {"symbol": symbol.upper(), "category": "spot"}
        data = await self._request("POST", "/v5/order/cancel-all", body=body, signed=True)
        return [BybitOrder(**o) for o in data.get("list", [])]

    async def get_order(self, symbol: str, order_id: Optional[str] = None, order_link_id: Optional[str] = None) -> BybitOrder:
        params = {"symbol": symbol.upper(), "category": "spot"}
        if order_id:
            params["orderId"] = order_id
        if order_link_id:
            params["orderLinkId"] = order_link_id
        data = await self._request("GET", "/v5/order/realtime", params=params, signed=True)
        items = data.get("list", [])
        return BybitOrder(**items[0]) if items else None

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[BybitOrder]:
        params = {"category": "spot"}
        if symbol:
            params["symbol"] = symbol.upper()
        data = await self._request("GET", "/v5/order/realtime", params=params, signed=True)
        return [BybitOrder(**o) for o in data.get("list", [])]

    async def get_positions(self) -> List[Dict]:
        data = await self._request("GET", "/v5/position/list", params={"category": "spot"}, signed=True)
        return data.get("list", [])

    async def get_wallet_balance(self, account_type: str = "UNIFIED") -> Dict:
        data = await self._request("GET", "/v5/account/wallet-balance", params={"accountType": account_type}, signed=True)
        return data.get("wallet", {})

    async def get_order_history(
        self,
        symbol: str,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: int = 500,
    ) -> List[BybitOrder]:
        params = {"symbol": symbol.upper(), "category": "spot", "limit": limit}
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        data = await self._request("GET", "/v5/order/history", params=params, signed=True)
        return [BybitOrder(**o) for o in data.get("list", [])]

    def _tf_to_bybit(self, timeframe: Timeframe) -> str:
        mapping = {
            Timeframe.MINUTE_1: "1",
            Timeframe.MINUTE_3: "3",
            Timeframe.MINUTE_5: "5",
            Timeframe.MINUTE_15: "15",
            Timeframe.MINUTE_30: "30",
            Timeframe.HOUR_1: "60",
            Timeframe.HOUR_2: "120",
            Timeframe.HOUR_4: "240",
            Timeframe.DAY_1: "D",
            Timeframe.WEEK_1: "W",
            Timeframe.MONTH_1: "M",
        }
        return mapping.get(timeframe, "60")


class BybitAPIError(Exception):
    def __init__(self, code: int, msg: str):
        self.code = code
        self.msg = msg
        super().__init__(f"Bybit API Error {code}: {msg}")


class BybitDataAdapter(DataAdapter):
    """Bybit exchange data adapter for market data."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: bool = True,
    ):
        super().__init__("bybit")
        self.connector = BybitConnector(
            api_key=api_key or "",
            api_secret=api_secret or "",
            testnet=testnet,
        )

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
                raise RuntimeError("Failed to connect to Bybit")
        interval = self.connector._tf_to_bybit(timeframe)
        start_ms = int(start_date.timestamp() * 1000)
        end_ms = int(end_date.timestamp() * 1000)
        klines = await self.connector.get_klines(symbol, interval, limit=1000, start=start_ms, end=end_ms)
        records = []
        for kline in klines:
            # Bybit returns [start, open, high, low, close, volume, turnover]
            records.append({
                "timestamp": datetime.fromtimestamp(int(kline[0]) / 1000, tz=timezone.utc),
                "open": Decimal(str(kline[1])),
                "high": Decimal(str(kline[2])),
                "low": Decimal(str(kline[3])),
                "close": Decimal(str(kline[4])),
                "volume": Decimal(str(kline[5])),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            })
        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        if not self.connector.is_connected():
            if not await self.connector.ping():
                return []
        symbols = await self.connector.get_symbols("spot")
        query = query.upper()
        results = []
        for sym in symbols[:100]:
            if query in sym:
                try:
                    info = await self.connector.get_symbol_info(sym)
                    results.append({
                        "symbol": sym,
                        "base_asset": info.get("baseCoin", ""),
                        "quote_asset": info.get("quoteCoin", ""),
                        "tick_size": info.get("priceFilter", {}).get("tickSize", "0.01"),
                        "min_qty": info.get("lotSizeFilter", {}).get("minOrderQty", "0.001"),
                        "status": info.get("status", ""),
                    })
                except Exception:
                    continue
        return results