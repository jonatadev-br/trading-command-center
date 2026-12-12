"""OKX exchange connector for crypto trading."""

import asyncio
import hmac
import hashlib
import base64
import time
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


class OKXOrderSide(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OKXOrderType(str, Enum):
    MARKET = "market"
    LIMIT = "limit"
    POST_ONLY = "post_only"
    FOK = "fok"
    IOC = "ioc"


class OKXOrderStatus(str, Enum):
    LIVE = "live"
    CANCELED = "canceled"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"


@dataclass
class OKXOrder:
    order_id: str
    client_order_id: str
    symbol: str
    side: str
    type: str
    tag: Optional[str]
    px: Optional[str]
    sz: str
    notional: Optional[str]
    filled_sz: str
    fill_px: Optional[str]
    trade_id: Optional[str]
    fill_px: Optional[str]
    state: str
    avg_px: Optional[str]
    c_time: int
    u_time: int


@dataclass
class OKXAccountInfo:
    account_id: str
    currency: str
    balance: Decimal
    available: Decimal
    frozen: Decimal


class OKXConnector:
    """OKX exchange connector via REST API."""

    TESTNET_URL = "https://www.okx.com"
    MAINNET_URL = "https://www.okx.com"

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        passphrase: str,
        testnet: bool = True,
    ):
        self.api_key = api_key
        self.api_secret = api_secret.encode("utf-8")
        self.passphrase = passphrase
        self.base_url = self.TESTNET_URL if testnet else self.MAINNET_URL
        self.client: Optional[httpx.AsyncClient] = None
        self._connected = False

    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    def _get_timestamp(self) -> str:
        return f"{int(time.time() * 1000)}.000Z"

    def _sign_request(self, timestamp: str, method: str, path: str, body: str = "") -> str:
        message = f"{timestamp}{method.upper()}{path}{body}"
        signature = hmac.new(
            self.api_secret,
            message.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        return base64.b64encode(signature).decode("utf-8")

    def _get_headers(self, method: str, path: str, body: str = "") -> Dict:
        timestamp = self._get_timestamp()
        signature = self._sign_request(timestamp, method, path, body)
        return {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": signature,
            "OK-ACCESS-TIMESTAMP": timestamp,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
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

        headers = self._get_headers(method, endpoint, json.dumps(body) if body else "")
        if signed:
            headers = self._get_headers(method, endpoint, json.dumps(body) if body else "")

        response = await self.client.request(
            method=method,
            url=url,
            params=params if method == "GET" else None,
            json=body if method == "POST" else None,
            headers=headers,
        )
        if response.status_code != 200:
            raise OKXAPIError(response.status_code, response.text)
        data = response.json()
        if data.get("code") != "0":
            raise OKXAPIError(data.get("code"), data.get("msg", "Unknown error"))
        return data.get("data", [])

    async def is_connected(self) -> bool:
        try:
            await self.get_server_time()
            self._connected = True
            return True
        except Exception:
            self._connected = False
            return False

    async def get_server_time(self) -> int:
        data = await self._request("GET", "/api/v5/public/time")
        return int(data[0]["ts"]) if data else 0

    async def get_symbols(self, inst_type: str = "SPOT") -> List[str]:
        data = await self._request("GET", "/api/v5/public/instruments", params={"instType": inst_type})
        return [s["instId"] for s in data if s.get("state") == "live"]

    async def get_symbol_info(self, symbol: str) -> Dict:
        data = await self._request("GET", "/api/v5/public/instruments", params={"instType": "SPOT", "instId": symbol.upper()})
        items = data
        return items[0] if items else {}

    async def get_candles(
        self,
        symbol: str,
        bar: str,
        limit: int = 100,
        before: Optional[str] = None,
        after: Optional[str] = None,
    ) -> List[Dict]:
        params = {"instId": symbol.upper(), "bar": bar, "limit": str(limit)}
        if before:
            params["before"] = before
        if after:
            params["after"] = after
        data = await self._request("GET", "/api/v5/market/candles", params=params)
        return data

    async def get_ticker(self, symbol: str) -> Dict:
        data = await self._request("GET", "/api/v5/market/ticker", params={"instId": symbol.upper()})
        items = data
        return items[0] if items else {}

    async def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        size: str,
        price: Optional[str] = None,
        reduce_only: bool = False,
        tp_trigger_px: Optional[str] = None,
        tp_trigger_px_type: Optional[str] = None,
        sl_trigger_px: Optional[str] = None,
        sl_trigger_px_type: Optional[str] = None,
    ) -> OKXOrder:
        body = {
            "instId": symbol.upper(),
            "tdMode": "cash",
            "side": side,
            "ordType": order_type,
            "sz": size,
            "reduceOnly": str(reduce_only).lower(),
        }
        if price is not None:
            body["px"] = price
        if tp_trigger_px is not None:
            body["tpTriggerPx"] = tp_trigger_px
        if tp_trigger_px_type is not None:
            body["tpTriggerPxType"] = tp_trigger_px_type
        if sl_trigger_px is not None:
            body["slTriggerPx"] = sl_trigger_px
        if sl_trigger_px_type is not None:
            body["slTriggerPxType"] = sl_trigger_px_type

        data = await self._request("POST", "/api/v5/trade/order", body=body, signed=True)
        items = data
        if items:
            return OKXOrder(**items[0])
        return None

    async def cancel_order(self, symbol: str, order_id: Optional[str] = None, client_order_id: Optional[str] = None) -> OKXOrder:
        body = {"instId": symbol.upper()}
        if order_id:
            body["ordId"] = order_id
        if client_order_id:
            body["cliOrdId"] = client_order_id
        data = await self._request("POST", "/api/v5/trade/cancel-order", body=body, signed=True)
        items = data.get("list", [])
        return OKXOrder(**items[0]) if items else None

    async def cancel_all_orders(self, symbol: str) -> List[OKXOrder]:
        body = {"instId": symbol.upper()}
        data = await self._request("POST", "/api/v5/trade/cancel-all-orders", body=body, signed=True)
        items = data.get("list", [])
        return [OKXOrder(**o) for o in items]

    async def get_order(self, symbol: str, order_id: Optional[str] = None, client_order_id: Optional[str] = None) -> Optional[OKXOrder]:
        params = {"instId": symbol.upper()}
        if order_id:
            params["ordId"] = order_id
        if client_order_id:
            params["cliOrdId"] = client_order_id
        data = await self._request("GET", "/api/v5/trade/order", params=params, signed=True)
        items = data
        return OKXOrder(**items[0]) if items else None

    async def get_open_orders(self, symbol: Optional[str] = None) -> List[OKXOrder]:
        params = {"instType": "SPOT"}
        if symbol:
            params["instId"] = symbol.upper()
        data = await self._request("GET", "/api/v5/trade/order", params=params, signed=True)
        return [OKXOrder(**o) for o in data]

    async def get_positions(self) -> List[Dict]:
        data = await self._request("GET", "/api/v5/trade/orders", params={"instType": "SPOT", "state": "filled"}, signed=True)
        return data

    async def get_wallet_balance(self, currency: str = "USDT") -> Dict:
        data = await self._request("GET", "/api/v5/account/balance", params={"ccy": currency.upper()}, signed=True)
        items = data
        return items[0] if items else {}

    def _tf_to_okx(self, timeframe: Timeframe) -> str:
        mapping = {
            Timeframe.MINUTE_1: "1m",
            Timeframe.MINUTE_3: "3m",
            Timeframe.MINUTE_5: "5m",
            Timeframe.MINUTE_15: "15m",
            Timeframe.MINUTE_30: "30m",
            Timeframe.HOUR_1: "1H",
            Timeframe.HOUR_2: "2H",
            Timeframe.HOUR_4: "4H",
            Timeframe.HOUR_6: "6H",
            Timeframe.HOUR_12: "12H",
            Timeframe.DAY_1: "1D",
            Timeframe.WEEK_1: "1W",
            Timeframe.MONTH_1: "1M",
        }
        return mapping.get(timeframe, "1H")


class OKXAPIError(Exception):
    def __init__(self, code: int, msg: str):
        self.code = code
        self.msg = msg
        super().__init__(f"OKX API Error {code}: {msg}")


class OKXDataAdapter(DataAdapter):
    """OKX exchange data adapter for market data."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        passphrase: Optional[str] = None,
        testnet: bool = True,
    ):
        super().__init__("okx")
        self.connector = OKXConnector(
            api_key=api_key or "",
            api_secret=api_secret or "",
            passphrase=passphrase or "",
            testnet=testnet,
        )

    def normalize_symbol(self, symbol: str) -> str:
        return symbol.upper().replace("-", "-")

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
                raise RuntimeError("Failed to connect to OKX")
        interval = self.connector._tf_to_okx(timeframe)
        start_ms = int(start_date.timestamp() * 1000)
        end_ms = int(end_date.timestamp() * 1000)
        candles = await self.connector.get_candles(
            symbol=symbol.upper(),
            bar=interval,
            limit=100,
            after=str(end_ms),
            before=str(start_ms),
        )
        records = []
        for candle in candles:
            # OKX returns [ts, open, high, low, close, vol, volCcy, volCcyQuote, confirm]
            records.append({
                "timestamp": datetime.fromtimestamp(int(candle[0]) / 1000, tz=timezone.utc),
                "open": Decimal(str(candle[1])),
                "high": Decimal(str(candle[2])),
                "low": Decimal(str(candle[3])),
                "close": Decimal(str(candle[4])),
                "volume": Decimal(str(candle[5])),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            })
        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        if not self.connector.is_connected():
            if not await self.connector.ping():
                return []
        symbols = await self.connector.get_symbols("SPOT")
        query = query.upper()
        results = []
        for sym in symbols[:100]:
            if query in sym:
                try:
                    info = await self.connector.get_symbol_info(sym)
                    results.append({
                        "symbol": sym,
                        "base_asset": info.get("baseCcy", ""),
                        "quote_asset": info.get("quoteCcy", ""),
                        "tick_size": info.get("tickSz", "0.01"),
                        "min_qty": info.get("minSz", "0.001"),
                        "status": info.get("state", ""),
                    })
                except Exception:
                    continue
        return results