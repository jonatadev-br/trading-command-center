"""Binance Spot Live Execution Adapter for real trading."""

import asyncio
import hmac
import hashlib
import time
import json
from decimal import Decimal
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
import httpx
import structlog

from app.core.config import get_settings
from app.models import OrderSide, OrderType, OrderStatus

logger = structlog.get_logger(__name__)
settings = get_settings()


class BinanceOrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class BinanceOrderType(str, Enum):
    LIMIT = "LIMIT"
    MARKET = "MARKET"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_LIMIT = "STOP_LOSS_LIMIT"
    TAKE_PROFIT = "TAKE_PROFIT"
    TAKE_PROFIT_LIMIT = "TAKE_PROFIT_LIMIT"
    LIMIT_MAKER = "LIMIT_MAKER"


class BinanceOrderStatus(str, Enum):
    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    PENDING_CANCEL = "PENDING_CANCEL"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


@dataclass
class BinanceOrder:
    symbol: str
    order_id: int
    client_order_id: str
    price: str
    orig_qty: str
    executed_qty: str
    cummulative_quote_qty: str
    status: str
    time_in_force: str
    type: str
    side: str
    stop_price: Optional[str] = None
    iceberg_qty: Optional[str] = None
    time: int = 0
    update_time: int = 0
    is_working: bool = True
    orig_quote_order_qty: Optional[str] = None


@dataclass
class BinanceAccountInfo:
    maker_commission: int
    taker_commission: int
    buyer_commission: int
    seller_commission: int
    can_trade: bool
    can_withdraw: bool
    can_deposit: bool
    update_time: int
    account_type: str
    balances: List[Dict]
    permissions: List[str]


class BinanceLiveExecution:
    """Binance Spot live execution adapter."""
    
    BASE_URL = "https://api.binance.com"
    TESTNET_URL = "https://testnet.binance.vision"
    
    def __init__(
        self,
        api_key: str,
        api_secret: str,
        testnet: bool = False,
        recv_window: int = 5000
    ):
        self.api_key = api_key
        self.api_secret = api_secret.encode('utf-8')
        self.base_url = self.TESTNET_URL if testnet else self.BASE_URL
        self.recv_window = recv_window
        self.client: Optional[httpx.AsyncClient] = None
        self._exchange_info: Optional[Dict] = None
        self._symbol_filters: Dict[str, Dict] = {}
    
    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        await self._load_exchange_info()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()
    
    def _sign_params(self, params: Dict) -> str:
        """Sign parameters for signed endpoints."""
        query_string = '&'.join([f"{k}={v}" for k, v in sorted(params.items())])
        signature = hmac.new(
            self.api_secret,
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature
    
    def _get_headers(self) -> Dict:
        return {"X-MBX-APIKEY": self.api_key}
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        signed: bool = False
    ) -> Dict:
        """Make HTTP request to Binance API."""
        if not self.client:
            raise RuntimeError("Client not initialized. Use async context manager.")
        
        url = f"{self.base_url}{endpoint}"
        headers = self._get_headers()
        
        if params is None:
            params = {}
        
        if signed:
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = self.recv_window
            params["signature"] = self._sign_params(params)
        
        response = await self.client.request(
            method=method,
            url=url,
            params=params,
            headers=headers
        )
        
        if response.status_code != 200:
            error_data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {"msg": response.text}
            raise BinanceAPIError(
                code=response.status_code,
                msg=error_data.get("msg", "Unknown error"),
                data=error_data
            )
        
        return response.json()
    
    async def _load_exchange_info(self):
        """Load exchange info for symbol filters."""
        data = await self._request("GET", "/api/v3/exchangeInfo")
        self._exchange_info = data
        for symbol_info in data.get("symbols", []):
            if symbol_info["status"] == "TRADING":
                filters = {}
                for f in symbol_info.get("filters", []):
                    filters[f["filterType"]] = f
                self._symbol_filters[symbol_info["symbol"]] = {
                    "baseAsset": symbol_info["baseAsset"],
                    "quoteAsset": symbol_info["quoteAsset"],
                    "filters": filters,
                    "baseAssetPrecision": symbol_info["baseAssetPrecision"],
                    "quoteAssetPrecision": symbol_info["quotePrecision"],
                }
    
    def _get_symbol_filter(self, symbol: str) -> Optional[Dict]:
        return self._symbol_filters.get(symbol.upper())
    
    def _round_quantity(self, symbol: str, quantity: Decimal) -> str:
        """Round quantity to symbol's step size."""
        filter_info = self._get_symbol_filter(symbol)
        if not filter_info:
            return str(quantity)
        
        lot_size = filter_info["filters"].get("LOT_SIZE")
        if not lot_size:
            return str(quantity)
        
        step_size = Decimal(lot_size["stepSize"])
        min_qty = Decimal(lot_size["minQty"])
        max_qty = Decimal(lot_size["maxQty"])
        
        # Round down to step size
        rounded = (quantity // step_size) * step_size
        
        # Ensure within bounds
        if rounded < min_qty:
            return "0"
        if rounded > max_qty:
            rounded = max_qty
        
        # Format with correct precision
        precision = len(str(step_size).split(".")[-1]) if "." in str(step_size) else 0
        return f"{rounded:.{precision}f}"
    
    def _round_price(self, symbol: str, price: Decimal) -> str:
        """Round price to symbol's tick size."""
        filter_info = self._get_symbol_filter(symbol)
        if not filter_info:
            return str(price)
        
        price_filter = filter_info["filters"].get("PRICE_FILTER")
        if not price_filter:
            return str(price)
        
        tick_size = Decimal(price_filter["tickSize"])
        min_price = Decimal(price_filter["minPrice"])
        max_price = Decimal(price_filter["maxPrice"])
        
        rounded = (price // tick_size) * tick_size
        
        if rounded < min_price:
            rounded = min_price
        if rounded > max_price:
            rounded = max_price
        
        precision = len(str(tick_size).split(".")[-1]) if "." in str(tick_size) else 0
        return f"{rounded:.{precision}f}"
    
    # ==================== Account Endpoints ====================
    
    async def get_account(self) -> BinanceAccountInfo:
        """Get account information."""
        data = await self._request("GET", "/api/v3/account", signed=True)
        return BinanceAccountInfo(**data)
    
    async def get_open_orders(self, symbol: Optional[str] = None) -> List[BinanceOrder]:
        """Get all open orders."""
        params = {}
        if symbol:
            params["symbol"] = symbol.upper()
        data = await self._request("GET", "/api/v3/openOrders", params=params, signed=True)
        return [BinanceOrder(**o) for o in data]
    
    async def get_all_orders(
        self,
        symbol: str,
        order_id: Optional[int] = None,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        limit: int = 500
    ) -> List[BinanceOrder]:
        """Get all orders for a symbol."""
        params = {"symbol": symbol.upper(), "limit": limit}
        if order_id:
            params["orderId"] = order_id
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        
        data = await self._request("GET", "/api/v3/allOrders", params=params, signed=True)
        return [BinanceOrder(**o) for o in data]
    
    # ==================== Order Endpoints ====================
    
    async def place_order(
        self,
        symbol: str,
        side: BinanceOrderSide,
        order_type: BinanceOrderType,
        quantity: Decimal,
        price: Optional[Decimal] = None,
        stop_price: Optional[Decimal] = None,
        time_in_force: str = "GTC",
        client_order_id: Optional[str] = None
    ) -> BinanceOrder:
        """Place a new order."""
        # Validate and round
        quantity_str = self._round_quantity(symbol, quantity)
        if quantity_str == "0":
            raise ValueError(f"Quantity too small for {symbol}")
        
        params = {
            "symbol": symbol.upper(),
            "side": side.value,
            "type": order_type.value,
            "quantity": quantity_str,
            "timeInForce": time_in_force,
        }
        
        if price is not None:
            params["price"] = self._round_price(symbol, price)
        
        if stop_price is not None:
            params["stopPrice"] = self._round_price(symbol, stop_price)
        
        if client_order_id:
            params["newClientOrderId"] = client_order_id
        
        data = await self._request("POST", "/api/v3/order", params=params, signed=True)
        return BinanceOrder(**data)
    
    async def place_market_order(
        self,
        symbol: str,
        side: BinanceOrderSide,
        quantity: Decimal
    ) -> BinanceOrder:
        """Place a market order (simplified)."""
        return await self.place_order(
            symbol=symbol,
            side=side,
            order_type=BinanceOrderType.MARKET,
            quantity=quantity,
        )
    
    async def place_limit_order(
        self,
        symbol: str,
        side: BinanceOrderSide,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC"
    ) -> BinanceOrder:
        """Place a limit order (simplified)."""
        return await self.place_order(
            symbol=symbol,
            side=side,
            order_type=BinanceOrderType.LIMIT,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
        )
    
    async def place_stop_loss_order(
        self,
        symbol: str,
        side: BinanceOrderSide,
        quantity: Decimal,
        stop_price: Decimal,
        limit_price: Optional[Decimal] = None
    ) -> BinanceOrder:
        """Place a stop-loss order."""
        order_type = BinanceOrderType.STOP_LOSS_LIMIT if limit_price else BinanceOrderType.STOP_LOSS
        return await self.place_order(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=limit_price,
            stop_price=stop_price,
        )
    
    async def place_oco_order(
        self,
        symbol: str,
        side: BinanceOrderSide,
        quantity: Decimal,
        price: Decimal,
        stop_price: Decimal,
        stop_limit_price: Optional[Decimal] = None
    ) -> Dict:
        """Place an OCO (One-Cancels-Other) order."""
        params = {
            "symbol": symbol.upper(),
            "side": side.value,
            "quantity": self._round_quantity(symbol, quantity),
            "price": self._round_price(symbol, price),
            "stopPrice": self._round_price(symbol, stop_price),
        }
        if stop_limit_price:
            params["stopLimitPrice"] = self._round_price(symbol, stop_limit_price)
            params["stopLimitTimeInForce"] = "GTC"
        
        data = await self._request("POST", "/api/v3/order/oco", params=params, signed=True)
        return data
    
    async def cancel_order(self, symbol: str, order_id: Optional[int] = None, client_order_id: Optional[str] = None) -> BinanceOrder:
        """Cancel an order."""
        params = {"symbol": symbol.upper()}
        if order_id:
            params["orderId"] = order_id
        if client_order_id:
            params["origClientOrderId"] = client_order_id
        
        data = await self._request("DELETE", "/api/v3/order", params=params, signed=True)
        return BinanceOrder(**data)
    
    async def cancel_all_orders(self, symbol: str) -> List[BinanceOrder]:
        """Cancel all open orders for a symbol."""
        data = await self._request("DELETE", "/api/v3/openOrders", params={"symbol": symbol.upper()}, signed=True)
        return [BinanceOrder(**o) for o in data]
    
    async def get_order(self, symbol: str, order_id: Optional[int] = None, client_order_id: Optional[str] = None) -> BinanceOrder:
        """Get order status."""
        params = {"symbol": symbol.upper()}
        if order_id:
            params["orderId"] = order_id
        if client_order_id:
            params["origClientOrderId"] = client_order_id
        
        data = await self._request("GET", "/api/v3/order", params=params, signed=True)
        return BinanceOrder(**data)
    
    # ==================== Market Data ====================
    
    async def get_ticker_price(self, symbol: str) -> Decimal:
        """Get current price for a symbol."""
        data = await self._request("GET", "/api/v3/ticker/price", params={"symbol": symbol.upper()})
        return Decimal(data["price"])
    
    async def get_ticker_24hr(self, symbol: str) -> Dict:
        """Get 24hr ticker statistics."""
        return await self._request("GET", "/api/v3/ticker/24hr", params={"symbol": symbol.upper()})
    
    async def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 500,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None
    ) -> List[List]:
        """Get kline/candlestick data."""
        params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time
        
        return await self._request("GET", "/api/v3/klines", params=params)
    
    # ==================== Helpers ====================
    
    async def get_balance(self, asset: str) -> Decimal:
        """Get free balance for an asset."""
        account = await self.get_account()
        for balance in account.balances:
            if balance["asset"] == asset.upper():
                return Decimal(balance["free"])
        return Decimal("0")
    
    async def get_usdt_balance(self) -> Decimal:
        """Get free USDT balance."""
        return await self.get_balance("USDT")
    
    def format_symbol(self, base: str, quote: str = "USDT") -> str:
        """Format symbol for Binance (e.g., BTCUSDT)."""
        return f"{base.upper()}{quote.upper()}"


class BinanceAPIError(Exception):
    def __init__(self, code: int, msg: str, data: Dict = None):
        self.code = code
        self.msg = msg
        self.data = data
        super().__init__(f"Binance API Error {code}: {msg}")


# Integration with existing system
class BinanceLiveExecutionAdapter:
    """Adapter to integrate Binance live execution with existing TradeExecutionSimulatorAgent."""
    
    def __init__(
        self,
        api_key: str,
        api_secret: str,
        testnet: bool = False
    ):
        self.execution = BinanceLiveExecution(api_key, api_secret, testnet)
        self._client_order_counter = 0
    
    async def __aenter__(self):
        await self.execution.__aenter__()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.execution.__aexit__(exc_type, exc_val, exc_tb)
    
    def _generate_client_order_id(self, prefix: str = "TCC") -> str:
        """Generate unique client order ID."""
        self._client_order_counter += 1
        return f"{prefix}_{int(time.time() * 1000)}_{self._client_order_counter}"
    
    async def place_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal
    ) -> Dict:
        """Place market order (compatible with existing interface)."""
        binance_side = BinanceOrderSide.BUY if side.lower() == "buy" else BinanceOrderSide.SELL
        order = await self.execution.place_market_order(
            symbol=symbol,
            side=binance_side,
            quantity=quantity,
            client_order_id=self._generate_client_order_id()
        )
        
        return {
            "order_id": order.order_id,
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "side": side,
            "type": "market",
            "status": order.status.lower(),
            "quantity": Decimal(order.orig_qty),
            "filled_qty": Decimal(order.executed_qty),
            "price": Decimal(order.price) if order.price else None,
            "avg_fill_price": Decimal(order.cummulative_quote_qty) / Decimal(order.executed_qty) if Decimal(order.executed_qty) > 0 else None,
            "timestamp": order.time,
        }
    
    async def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC"
    ) -> Dict:
        """Place limit order."""
        binance_side = BinanceOrderSide.BUY if side.lower() == "buy" else BinanceOrderSide.SELL
        order = await self.execution.place_limit_order(
            symbol=symbol,
            side=binance_side,
            quantity=quantity,
            price=price,
            time_in_force=time_in_force,
            client_order_id=self._generate_client_order_id()
        )
        
        return {
            "order_id": order.order_id,
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "side": side,
            "type": "limit",
            "status": order.status.lower(),
            "quantity": Decimal(order.orig_qty),
            "filled_qty": Decimal(order.executed_qty),
            "price": Decimal(order.price) if order.price else None,
            "timestamp": order.time,
        }
    
    async def place_stop_loss(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
        limit_price: Optional[Decimal] = None
    ) -> Dict:
        """Place stop-loss order."""
        binance_side = BinanceOrderSide.BUY if side.lower() == "buy" else BinanceOrderSide.SELL
        order = await self.execution.place_stop_loss_order(
            symbol=symbol,
            side=binance_side,
            quantity=quantity,
            stop_price=stop_price,
            limit_price=limit_price,
            client_order_id=self._generate_client_order_id()
        )
        
        return {
            "order_id": order.order_id,
            "client_order_id": order.client_order_id,
            "symbol": order.symbol,
            "side": side,
            "type": "stop_loss",
            "status": order.status.lower(),
            "quantity": Decimal(order.orig_qty),
            "stop_price": Decimal(order.stop_price) if order.stop_price else None,
            "timestamp": order.time,
        }
    
    async def cancel_order(self, symbol: str, order_id: int) -> bool:
        """Cancel an order."""
        try:
            await self.execution.cancel_order(symbol=symbol, order_id=order_id)
            return True
        except BinanceAPIError:
            return False
    
    async def get_position(self, symbol: str) -> Optional[Dict]:
        """Get position (spot = balance of base asset)."""
        # For spot, position = balance of base asset
        base_asset = symbol.replace("USDT", "").replace("BUSD", "").replace("USDC", "")
        balance = await self.execution.get_balance(base_asset)
        if balance > 0:
            ticker = await self.execution.get_ticker_price(symbol)
            return {
                "symbol": symbol,
                "side": "long",
                "quantity": balance,
                "entry_price": None,  # Would need order history
                "current_price": ticker,
                "unrealized_pnl": None,
            }
        return None
    
    async def get_account_balance(self) -> Dict:
        """Get account balances."""
        account = await self.execution.get_account()
        balances = {}
        for b in account.balances:
            free = Decimal(b["free"])
            locked = Decimal(b["locked"])
            if free > 0 or locked > 0:
                balances[b["asset"]] = {"free": free, "locked": locked}
        return {
            "balances": balances,
            "can_trade": account.can_trade,
            "account_type": account.account_type,
        }


# Factory function for easy integration
async def create_binance_adapter(
    api_key: str,
    api_secret: str,
    testnet: bool = False
) -> BinanceLiveExecutionAdapter:
    """Create and initialize Binance adapter."""
    adapter = BinanceLiveExecutionAdapter(api_key, api_secret, testnet)
    await adapter.__aenter__()
    return adapter