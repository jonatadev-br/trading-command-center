"""Data ingestion service with multiple source adapters."""

import asyncio
import csv
import hashlib
import io
import os
import zipfile
from abc import ABC, abstractmethod
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Optional, List, Dict, Any, AsyncGenerator, Tuple
from urllib.parse import urljoin

import aiofiles
import httpx
import pandas as pd
import structlog
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db_session
from app.models import (
    Instrument,
    OHLCVData,
    DataSource,
    DataDownloadLog,
    AssetClass,
    Exchange,
    Timeframe,
)

logger = structlog.get_logger(__name__)
settings = get_settings()


class DataAdapter(ABC):
    """Abstract base class for data adapters."""

    def __init__(self, source_name: str):
        self.source_name = source_name
        self.client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    @abstractmethod
    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Fetch OHLCV data from source."""
        pass

    @abstractmethod
    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Search for instruments."""
        pass

    @abstractmethod
    def normalize_symbol(self, symbol: str) -> str:
        """Normalize symbol to internal format."""
        pass

    async def _get_or_create_source(self, session: AsyncSession) -> DataSource:
        """Get or create data source record."""
        result = await session.execute(
            select(DataSource).where(DataSource.name == self.source_name)
        )
        source = result.scalar_one_or_none()
        if not source:
            source = DataSource(
                name=self.source_name,
                display_name=self.source_name.title(),
                is_active=True,
                is_free=True,
            )
            session.add(source)
            await session.flush()
        return source


class CSVDataAdapter(DataAdapter):
    """CSV file data adapter for local files with advanced column detection."""

    def __init__(self):
        super().__init__("csv_import")

    # Comprehensive column name mappings for auto-detection
    TIMESTAMP_COLUMNS = {
        "timestamp", "time", "date", "datetime", "dt", "ts", "t",
        "open_time", "close_time", "open_time_ms", "close_time_ms",
        "open_timestamp", "close_timestamp", "bar_time", "period_start",
    }
    
    OPEN_COLUMNS = {"open", "o", "open_price", "openprice", "open_price_bid", "open_price_ask"}
    HIGH_COLUMNS = {"high", "h", "high_price", "highprice", "high_price_bid", "high_price_ask", "max"}
    LOW_COLUMNS = {"low", "l", "low_price", "lowprice", "low_price_bid", "low_price_ask", "min"}
    CLOSE_COLUMNS = {"close", "c", "close_price", "closeprice", "close_price_bid", "close_price_ask", "last", "last_price"}
    VOLUME_COLUMNS = {"volume", "vol", "v", "volumeto", "volumefrom", "quantity", "qty", "size", "amount", "tick_volume", "real_volume"}
    
    OPTIONAL_COLUMNS = {
        "vwap": {"vwap", "volume_weighted_average_price"},
        "trades": {"trades", "trade_count", "count", "n_trades", "num_trades"},
        "spread": {"spread", "bid_ask_spread", "spread_pips"},
        "turnover": {"turnover", "turnover_volume"},
    }

    def __init__(self):
        super().__init__("csv_import")

    def _detect_delimiter(self, file_path: Path) -> str:
        """Auto-detect CSV delimiter."""
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            sample = f.read(4096)
        # Check common delimiters
        delimiters = [',', ';', '\t', '|']
        delimiter_counts = {d: sample.count(d) for d in delimiters}
        return max(delimiter_counts, key=delimiter_counts.get)

    def _detect_columns(self, df: pd.DataFrame) -> Dict[str, str]:
        """Auto-detect column mapping from DataFrame columns."""
        cols_lower = {col.lower().strip(): col for col in df.columns}
        mapping = {}
        
        # Detect timestamp column
        for candidate in self.TIMESTAMP_COLUMNS:
            if candidate in cols_lower:
                mapping["timestamp"] = cols_lower[candidate]
                break
        
        # Detect OHLCV columns
        for candidate in self.OPEN_COLUMNS:
            if candidate in cols_lower:
                mapping["open"] = cols_lower[candidate]
                break
        
        for candidate in self.HIGH_COLUMNS:
            if candidate in cols_lower:
                mapping["high"] = cols_lower[candidate]
                break
        
        for candidate in self.LOW_COLUMNS:
            if candidate in cols_lower:
                mapping["low"] = cols_lower[candidate]
                break
        
        for candidate in self.CLOSE_COLUMNS:
            if candidate in cols_lower:
                mapping["close"] = cols_lower[candidate]
                break
        
        for candidate in self.VOLUME_COLUMNS:
            if candidate in cols_lower:
                mapping["volume"] = cols_lower[candidate]
                break
        
        # Detect optional columns
        for standard_name, candidates in self.OPTIONAL_COLUMNS.items():
            for candidate in candidates:
                if candidate in cols_lower:
                    mapping[standard_name] = cols_lower[candidate]
                    break
        
        return mapping

    def _parse_timestamps(self, df: pd.DataFrame, timestamp_col: str) -> pd.Series:
        """Parse timestamps with multiple format attempts."""
        # Try multiple parsing strategies
        strategies = [
            # UTC ISO format
            lambda s: pd.to_datetime(s, utc=True, format='ISO8601'),
            # Unix timestamp (seconds)
            lambda s: pd.to_datetime(s, unit='s', utc=True),
            # Unix timestamp (milliseconds)
            lambda s: pd.to_datetime(s, unit='ms', utc=True),
            # Unix timestamp (microseconds)
            lambda s: pd.to_datetime(s, unit='us', utc=True),
            # Common formats
            lambda s: pd.to_datetime(s, utc=True, format='%Y-%m-%d %H:%M:%S'),
            lambda s: pd.to_datetime(s, utc=True, format='%Y-%m-%d %H:%M:%S.%f'),
            lambda s: pd.to_datetime(s, utc=True, format='%Y/%m/%d %H:%M:%S'),
            lambda s: pd.to_datetime(s, utc=True, format='%d.%m.%Y %H:%M:%S'),
            lambda s: pd.to_datetime(s, utc=True, format='%m/%d/%Y %H:%M:%S'),
            # Generic fallback
            lambda s: pd.to_datetime(s, utc=True, infer_datetime_format=True),
        ]
        
        for strategy in strategies:
            try:
                result = strategy(df[timestamp_col])
                # Validate: all timestamps should be reasonable (not NaT, not year 1970 unless intended)
                if result.notna().all() and (result.dt.year > 1980).all():
                    return result
            except Exception:
                continue
        
        # Last resort: try without utc
        try:
            result = pd.to_datetime(df[timestamp_col], utc=False)
            if result.notna().all():
                # Localize to UTC if naive
                if result.dt.tz is None:
                    result = result.dt.tz_localize('UTC')
                return result
        except Exception:
            pass
        
        raise ValueError(f"Could not parse timestamps in column '{timestamp_col}'. Sample values: {df[timestamp_col].head(5).tolist()}")

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        file_path: str,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Read OHLCV data from CSV file with advanced column detection."""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {file_path}")

        # Auto-detect delimiter
        delimiter = kwargs.get("delimiter") or self._detect_delimiter(path)
        
        # Read CSV with pandas
        try:
            df = pd.read_csv(path, delimiter=delimiter, encoding='utf-8')
        except UnicodeDecodeError:
            # Try other encodings
            for encoding in ['latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    df = pd.read_csv(path, delimiter=delimiter, encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError("Could not decode CSV file with any supported encoding")

        # Auto-detect column mapping
        column_mapping = self._detect_columns(df)
        
        # Check required columns
        required = ["timestamp", "open", "high", "low", "close", "volume"]
        missing = [col for col in required if col not in column_mapping]
        if missing:
            # Provide helpful error with detected columns
            detected = list(column_mapping.keys())
            available_cols = list(df.columns)
            raise ValueError(
                f"Missing required columns: {missing}. "
                f"Detected columns: {detected}. "
                f"Available columns in file: {available_cols}. "
                f"Expected column names (case-insensitive): "
                f"timestamp={self.TIMESTAMP_COLUMNS}, "
                f"open={self.OPEN_COLUMNS}, "
                f"high={self.HIGH_COLUMNS}, "
                f"low={self.LOW_COLUMNS}, "
                f"close={self.CLOSE_COLUMNS}, "
                f"volume={self.VOLUME_COLUMNS}"
            )

        # Rename columns to standard names
        rename_dict = {v: k for k, v in column_mapping.items() if k in required}
        df = df.rename(columns=rename_dict)

        # Parse timestamps with multiple format attempts
        df["timestamp"] = self._parse_timestamps(df, "timestamp")

        # Ensure numeric columns
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors='coerce')

        # Drop rows with NaN in required columns
        df = df.dropna(subset=["timestamp", "open", "high", "low", "close", "volume"])

        # Filter by date range
        df = df[(df["timestamp"] >= start_date) & (df["timestamp"] <= end_date)]

        # Sort by timestamp
        df = df.sort_values("timestamp")

        # Convert to list of dicts
        records = []
        for _, row in df.iterrows():
            record = {
                "timestamp": row["timestamp"].to_pydatetime(),
                "open": Decimal(str(row["open"])),
                "high": Decimal(str(row["high"])),
                "low": Decimal(str(row["low"])),
                "close": Decimal(str(row["close"])),
                "volume": Decimal(str(row["volume"])),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            }
            # Add optional fields if present
            if "vwap" in column_mapping and column_mapping["vwap"] in df.columns:
                record["vwap"] = Decimal(str(row[column_mapping["vwap"]])) if pd.notna(row[column_mapping["vwap"]]) else None
            if "trades" in column_mapping and column_mapping["trades"] in df.columns:
                record["trades_count"] = int(row[column_mapping["trades"]]) if pd.notna(row[column_mapping["trades"]]) else None
            if "spread" in column_mapping and column_mapping["spread"] in df.columns:
                record["spread"] = Decimal(str(row[column_mapping["spread"]])) if pd.notna(row[column_mapping["spread"]]) else None
            
            records.append(record)

        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Search not applicable for CSV."""
        return []

    def normalize_symbol(self, symbol: str) -> str:
        return symbol.upper()


class StooqDataAdapter(DataAdapter):
    """Stooq.pl data adapter (free, no API key)."""

    BASE_URL = "https://stooq.com/q/d/l/"

    def __init__(self):
        super().__init__("stooq")

    def normalize_symbol(self, symbol: str) -> str:
        """Convert to Stooq format (e.g., EURUSD -> eurusd)."""
        return symbol.lower().replace("/", "").replace(".", "")

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Fetch data from Stooq."""
        stooq_symbol = self.normalize_symbol(symbol)

        # Stooq timeframe mapping
        tf_map = {
            Timeframe.DAY_1: "d",
            Timeframe.WEEK_1: "w",
            Timeframe.MONTH_1: "m",
        }
        tf = tf_map.get(timeframe, "d")

        url = f"{self.BASE_URL}?s={stooq_symbol}&i={tf}"

        if not self.client:
            raise RuntimeError("Client not initialized. Use async context manager.")

        response = await self.client.get(url)
        response.raise_for_status()

        # Parse CSV response
        content = response.text
        reader = csv.DictReader(io.StringIO(content))

        records = []
        for row in reader:
            try:
                ts = datetime.strptime(row["Date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                if start_date <= ts <= end_date:
                    records.append({
                        "timestamp": ts,
                        "open": Decimal(row["Open"]),
                        "high": Decimal(row["High"]),
                        "low": Decimal(row["Low"]),
                        "close": Decimal(row["Close"]),
                        "volume": Decimal(row.get("Volume", "0")),
                        "symbol": symbol.upper(),
                        "timeframe": timeframe,
                    })
            except (ValueError, KeyError) as e:
                logger.warning("Failed to parse Stooq row", row=row, error=str(e))
                continue

        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Stooq doesn't have a search API."""
        return []


class YahooFinanceAdapter(DataAdapter):
    """Yahoo Finance adapter using yfinance library."""

    def __init__(self):
        super().__init__("yahoo_finance")
        self._yf = None

    def _get_yf(self):
        """Lazy import yfinance."""
        if self._yf is None:
            import yfinance as yf
            self._yf = yf
        return self._yf

    def normalize_symbol(self, symbol: str) -> str:
        """Convert to Yahoo format."""
        # Yahoo uses specific suffixes
        symbol = symbol.upper()
        if "/" in symbol:
            base, quote = symbol.split("/")
            # Forex format: EURUSD=X
            if len(base) == 3 and len(quote) == 3:
                return f"{base}{quote}=X"
        return symbol

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Fetch data from Yahoo Finance."""
        yf_symbol = self.normalize_symbol(symbol)

        # Yahoo timeframe mapping
        tf_map = {
            Timeframe.MINUTE_1: "1m",
            Timeframe.MINUTE_5: "5m",
            Timeframe.MINUTE_15: "15m",
            Timeframe.MINUTE_30: "30m",
            Timeframe.HOUR_1: "1h",
            Timeframe.DAY_1: "1d",
            Timeframe.WEEK_1: "1wk",
            Timeframe.MONTH_1: "1mo",
        }
        interval = tf_map.get(timeframe, "1d")

        # Yahoo limits: 1m data only last 7 days, 1h only last 730 days
        if interval in ["1m", "2m", "5m", "15m", "30m", "60m", "90m"]:
            max_days = 7 if interval == "1m" else 60
            if (end_date - start_date).days > max_days:
                logger.warning(
                    "Yahoo Finance interval limited",
                    interval=interval,
                    max_days=max_days,
                    requested_days=(end_date - start_date).days
                )

        yf = self._get_yf()
        ticker = yf.Ticker(yf_symbol)

        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        hist = await loop.run_in_executor(
            None,
            lambda: ticker.history(
                start=start_date,
                end=end_date + timedelta(days=1),
                interval=interval,
                auto_adjust=True,
                actions=False,
            )
        )

        if hist.empty:
            return []

        records = []
        for ts, row in hist.iterrows():
            ts = ts.to_pydatetime()
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            records.append({
                "timestamp": ts,
                "open": Decimal(str(row["Open"])),
                "high": Decimal(str(row["High"])),
                "low": Decimal(str(row["Low"])),
                "close": Decimal(str(row["Close"])),
                "volume": Decimal(str(row["Volume"])),
                "symbol": symbol.upper(),
                "timeframe": timeframe,
            })

        return records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Search Yahoo Finance (limited)."""
        # Yahoo doesn't have a public search API
        return []


class BinanceDataAdapter(DataAdapter):
    """Binance public API adapter for crypto data."""

    BASE_URL = "https://api.binance.com"
    TESTNET_URL = "https://testnet.binance.vision"

    def __init__(self, testnet: bool = True):
        super().__init__("binance")
        self.base_url = self.TESTNET_URL if testnet else self.BASE_URL

    def normalize_symbol(self, symbol: str) -> str:
        """Convert to Binance format (e.g., BTC/USDT -> BTCUSDT)."""
        return symbol.upper().replace("/", "").replace("-", "")

    async def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Fetch klines from Binance."""
        binance_symbol = self.normalize_symbol(symbol)

        # Binance timeframe mapping
        tf_map = {
            Timeframe.SECOND_1: "1s",
            Timeframe.MINUTE_1: "1m",
            Timeframe.MINUTE_3: "3m",
            Timeframe.MINUTE_5: "5m",
            Timeframe.MINUTE_15: "15m",
            Timeframe.MINUTE_30: "30m",
            Timeframe.HOUR_1: "1h",
            Timeframe.HOUR_2: "2h",
            Timeframe.HOUR_4: "4h",
            Timeframe.HOUR_6: "6h",
            Timeframe.HOUR_8: "8h",
            Timeframe.HOUR_12: "12h",
            Timeframe.DAY_1: "1d",
            Timeframe.WEEK_1: "1w",
            Timeframe.MONTH_1: "1M",
        }
        interval = tf_map.get(timeframe)
        if not interval:
            raise ValueError(f"Unsupported timeframe for Binance: {timeframe}")

        # Convert to milliseconds
        start_ms = int(start_date.timestamp() * 1000)
        end_ms = int(end_date.timestamp() * 1000)

        all_records = []
        limit = 1000  # Binance max per request

        while start_ms < end_ms:
            params = {
                "symbol": binance_symbol,
                "interval": interval,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            }

            if not self.client:
                raise RuntimeError("Client not initialized")

            response = await self.client.get(f"{self.base_url}/api/v3/klines", params=params)
            response.raise_for_status()
            data = response.json()

            if not data:
                break

            for kline in data:
                ts = datetime.fromtimestamp(kline[0] / 1000, tz=timezone.utc)
                all_records.append({
                    "timestamp": ts,
                    "open": Decimal(kline[1]),
                    "high": Decimal(kline[2]),
                    "low": Decimal(kline[3]),
                    "close": Decimal(kline[4]),
                    "volume": Decimal(kline[5]),
                    "symbol": symbol.upper(),
                    "timeframe": timeframe,
                })

            # Next batch starts after last kline
            start_ms = data[-1][0] + 1

            # Rate limiting
            await asyncio.sleep(0.1)

        return all_records

    async def search_instruments(self, query: str) -> List[Dict[str, Any]]:
        """Get exchange info and filter."""
        if not self.client:
            raise RuntimeError("Client not initialized")

        response = await self.client.get(f"{self.base_url}/api/v3/exchangeInfo")
        response.raise_for_status()
        data = response.json()

        query = query.upper()
        results = []
        for symbol_info in data.get("symbols", []):
            if query in symbol_info["symbol"] or query in symbol_info["baseAsset"] or query in symbol_info["quoteAsset"]:
                results.append({
                    "symbol": symbol_info["symbol"],
                    "base_asset": symbol_info["baseAsset"],
                    "quote_asset": symbol_info["quoteAsset"],
                    "status": symbol_info["status"],
                })

        return results[:50]


class DataIngestionService:
    """Main service for data ingestion and management."""

    def __init__(self):
        self.adapters = {
            "csv": CSVDataAdapter(),
            "stooq": StooqDataAdapter(),
            "yahoo": YahooFinanceAdapter(),
            "binance": BinanceDataAdapter(testnet=settings.binance_testnet),
        }

    async def import_csv(
        self,
        file_path: str,
        symbol: str,
        timeframe: Timeframe,
        asset_class: AssetClass,
        exchange: Exchange,
        currency: str = "USD",
        quote_currency: str = "USD",
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Import OHLCV data from CSV file."""
        async with self.adapters["csv"] as adapter:
            # Get or create instrument
            async with get_db_session() as session:
                instrument = await self._get_or_create_instrument(
                    session, symbol, asset_class, exchange, currency, quote_currency
                )

                # Determine date range from file if not provided
                if start_date is None or end_date is None:
                    df = pd.read_csv(file_path, nrows=5)
                    # Try to parse first and last timestamps
                    pass

                # Default to wide range
                if start_date is None:
                    start_date = datetime(1970, 1, 1, tzinfo=timezone.utc)
                if end_date is None:
                    end_date = datetime.now(timezone.utc)

                # Fetch data
                records = await adapter.fetch_ohlcv(
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    file_path=file_path,
                )

                # Store data
                inserted, updated, skipped = await self._store_ohlcv(
                    session, instrument, records, "csv_import"
                )

                # Log download
                await self._log_download(
                    session,
                    source_name="csv_import",
                    instrument_id=instrument.id,
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    records_downloaded=len(records),
                    records_inserted=inserted,
                    records_updated=updated,
                    records_skipped=skipped,
                    status="success",
                    file_path=file_path,
                )

                return {
                    "instrument_id": instrument.id,
                    "symbol": symbol,
                    "timeframe": timeframe.value,
                    "records_processed": len(records),
                    "inserted": inserted,
                    "updated": updated,
                    "skipped": skipped,
                }

    async def download_from_source(
        self,
        source: str,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        asset_class: Optional[AssetClass] = None,
        exchange: Optional[Exchange] = None,
    ) -> Dict[str, Any]:
        """Download data from a configured source."""
        adapter = self.adapters.get(source)
        if not adapter:
            raise ValueError(f"Unknown data source: {source}")

        async with adapter:
            async with get_db_session() as session:
                # Get or create instrument
                if asset_class is None or exchange is None:
                    # Try to infer from symbol
                    asset_class, exchange = self._infer_instrument_details(symbol)

                instrument = await self._get_or_create_instrument(
                    session, symbol, asset_class, exchange, "USD", "USD"
                )

                # Fetch data
                records = await adapter.fetch_ohlcv(
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                )

                # Store data
                inserted, updated, skipped = await self._store_ohlcv(
                    session, instrument, records, source
                )

                # Log download
                await self._log_download(
                    session,
                    source_name=source,
                    instrument_id=instrument.id,
                    symbol=symbol,
                    timeframe=timeframe,
                    start_date=start_date,
                    end_date=end_date,
                    records_downloaded=len(records),
                    records_inserted=inserted,
                    records_updated=updated,
                    records_skipped=skipped,
                    status="success" if inserted + updated > 0 else "partial",
                )

                return {
                    "instrument_id": instrument.id,
                    "symbol": symbol,
                    "timeframe": timeframe.value,
                    "records_processed": len(records),
                    "inserted": inserted,
                    "updated": updated,
                    "skipped": skipped,
                }

    async def _get_or_create_instrument(
        self,
        session: AsyncSession,
        symbol: str,
        asset_class: AssetClass,
        exchange: Exchange,
        currency: str,
        quote_currency: str,
    ) -> Instrument:
        """Get or create instrument record."""
        result = await session.execute(
            select(Instrument).where(Instrument.symbol == symbol.upper())
        )
        instrument = result.scalar_one_or_none()

        if not instrument:
            instrument = Instrument(
                symbol=symbol.upper(),
                name=symbol.upper(),
                asset_class=asset_class,
                exchange=exchange,
                currency=currency,
                quote_currency=quote_currency,
                is_active=True,
                is_tradable=True,
            )
            session.add(instrument)
            await session.flush()

        return instrument

    def _infer_instrument_details(self, symbol: str) -> Tuple[AssetClass, Exchange]:
        """Infer asset class and exchange from symbol."""
        symbol = symbol.upper()

        # Crypto
        if any(x in symbol for x in ["BTC", "ETH", "USDT", "BUSD", "USDC", "BNB", "SOL", "ADA", "DOT"]):
            if "/" in symbol or symbol.endswith("USDT") or symbol.endswith("BUSD"):
                return AssetClass.CRYPTO, Exchange.BINANCE

        # Forex
        if len(symbol) == 6 and symbol[:3].isalpha() and symbol[3:].isalpha():
            return AssetClass.FOREX, Exchange.INTERBANK

        # Metals
        if symbol in ["XAUUSD", "XAGUSD", "GOLD", "SILVER"]:
            return AssetClass.METALS, Exchange.LBMA

        # Indices
        if symbol in ["US30", "US500", "USTEC", "DE40", "UK100", "JP225", "SPX", "NDX", "DJI"]:
            return AssetClass.INDICES, Exchange.CME

        # Default to stocks
        return AssetClass.STOCKS, Exchange.NASDAQ

    async def _store_ohlcv(
        self,
        session: AsyncSession,
        instrument: Instrument,
        records: List[Dict[str, Any]],
        source: str,
    ) -> Tuple[int, int, int]:
        """Store OHLCV records, handling duplicates."""
        if not records:
            return 0, 0, 0

        inserted = 0
        updated = 0
        skipped = 0

        for record in records:
            # Check for existing
            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == record["timeframe"],
                        OHLCVData.timestamp == record["timestamp"],
                    )
                )
            )
            existing = result.scalar_one_or_none()

            if existing:
                # Update if data differs
                changed = False
                for field in ["open", "high", "low", "close", "volume"]:
                    if getattr(existing, field) != record[field]:
                        setattr(existing, field, record[field])
                        changed = True

                if changed:
                    existing.data_source = source
                    existing.updated_at = datetime.now(timezone.utc)
                    updated += 1
                else:
                    skipped += 1
            else:
                ohlcv = OHLCVData(
                    instrument_id=instrument.id,
                    symbol=instrument.symbol,
                    timeframe=record["timeframe"],
                    timestamp=record["timestamp"],
                    open=record["open"],
                    high=record["high"],
                    low=record["low"],
                    close=record["close"],
                    volume=record["volume"],
                    data_source=source,
                    is_complete=True,
                )
                session.add(ohlcv)
                inserted += 1

        await session.flush()
        return inserted, updated, skipped

    async def _log_download(
        self,
        session: AsyncSession,
        source_name: str,
        instrument_id: int,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
        records_downloaded: int,
        records_inserted: int,
        records_updated: int,
        records_skipped: int,
        status: str,
        error_message: Optional[str] = None,
        file_path: Optional[str] = None,
    ) -> None:
        """Log download activity."""
        # Get source ID
        result = await session.execute(
            select(DataSource.id).where(DataSource.name == source_name)
        )
        source_id = result.scalar_one_or_none()

        log = DataDownloadLog(
            data_source_id=source_id,
            instrument_id=instrument_id,
            symbol=symbol,
            timeframe=timeframe,
            start_date=start_date,
            end_date=end_date,
            records_downloaded=records_downloaded,
            records_inserted=records_inserted,
            records_updated=records_updated,
            records_skipped=records_skipped,
            status=status,
            error_message=error_message,
            file_path=file_path,
        )
        session.add(log)

    async def get_available_data(
        self,
        symbol: str,
        timeframe: Timeframe,
    ) -> Dict[str, Any]:
        """Get info about available data for a symbol/timeframe."""
        async with get_db_session() as session:
            # Get instrument
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()

            if not instrument:
                return {"exists": False}

            # Get data range
            result = await session.execute(
                select(
                    func.min(OHLCVData.timestamp),
                    func.max(OHLCVData.timestamp),
                    func.count(OHLCVData.id),
                ).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == timeframe,
                    )
                )
            )
            min_ts, max_ts, count = result.one()

            return {
                "exists": True,
                "instrument_id": instrument.id,
                "symbol": instrument.symbol,
                "timeframe": timeframe.value,
                "record_count": count,
                "first_date": min_ts.isoformat() if min_ts else None,
                "last_date": max_ts.isoformat() if max_ts else None,
            }

    async def detect_gaps(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
    ) -> List[Dict[str, Any]]:
        """Detect missing candles in data."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()

            if not instrument:
                return []

            # Get all timestamps
            result = await session.execute(
                select(OHLCVData.timestamp).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == timeframe,
                        OHLCVData.timestamp >= start_date,
                        OHLCVData.timestamp <= end_date,
                    )
                ).order_by(OHLCVData.timestamp)
            )
            timestamps = [row[0] for row in result.all()]

            if not timestamps:
                return [{"gap_start": start_date, "gap_end": end_date, "missing_count": "unknown"}]

            # Expected interval
            interval_seconds = {
                Timeframe.MINUTE_1: 60,
                Timeframe.MINUTE_5: 300,
                Timeframe.MINUTE_15: 900,
                Timeframe.MINUTE_30: 1800,
                Timeframe.HOUR_1: 3600,
                Timeframe.HOUR_4: 14400,
                Timeframe.DAY_1: 86400,
                Timeframe.WEEK_1: 604800,
            }.get(timeframe, 3600)

            gaps = []
            expected = start_date
            for ts in timestamps:
                while expected < ts:
                    gap_end = min(expected + timedelta(seconds=interval_seconds), ts)
                    gaps.append({
                        "gap_start": expected.isoformat(),
                        "gap_end": gap_end.isoformat(),
                        "missing_count": 1,
                    })
                    expected = gap_end
                expected = ts + timedelta(seconds=interval_seconds)

            # Check after last timestamp
            while expected <= end_date:
                gap_end = min(expected + timedelta(seconds=interval_seconds), end_date)
                gaps.append({
                    "gap_start": expected.isoformat(),
                    "gap_end": gap_end.isoformat(),
                    "missing_count": 1,
                })
                expected = gap_end

            return gaps

    async def validate_data_quality(
        self,
        symbol: str,
        timeframe: Timeframe,
        start_date: datetime,
        end_date: datetime,
    ) -> Dict[str, Any]:
        """Validate data quality for a symbol/timeframe."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()

            if not instrument:
                return {"valid": False, "error": "Instrument not found"}

            # Get data
            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == timeframe,
                        OHLCVData.timestamp >= start_date,
                        OHLCVData.timestamp <= end_date,
                    )
                ).order_by(OHLCVData.timestamp)
            )
            records = result.scalars().all()

            if not records:
                return {"valid": False, "error": "No data found"}

            issues = []
            prev_close = None

            for i, record in enumerate(records):
                # Check for zero/negative prices
                if record.open <= 0 or record.high <= 0 or record.low <= 0 or record.close <= 0:
                    issues.append(f"Row {i}: Non-positive prices")

                # Check high >= low
                if record.high < record.low:
                    issues.append(f"Row {i}: High < Low")

                # Check open/close within high/low
                if not (record.low <= record.open <= record.high):
                    issues.append(f"Row {i}: Open outside High/Low range")
                if not (record.low <= record.close <= record.high):
                    issues.append(f"Row {i}: Close outside High/Low range")

                # Check volume
                if record.volume < 0:
                    issues.append(f"Row {i}: Negative volume")

                # Check for large gaps (more than 10% change)
                if prev_close is not None:
                    change = abs(float(record.close - prev_close) / prev_close)
                    if change > 0.5:  # 50% change
                        issues.append(f"Row {i}: Large price jump ({change:.1%})")

                prev_close = record.close

            # Check timestamp continuity
            expected_interval = {
                Timeframe.MINUTE_1: 60,
                Timeframe.MINUTE_5: 300,
                Timeframe.MINUTE_15: 900,
                Timeframe.MINUTE_30: 1800,
                Timeframe.HOUR_1: 3600,
                Timeframe.HOUR_4: 14400,
                Timeframe.DAY_1: 86400,
            }.get(timeframe, 3600)

            for i in range(1, len(records)):
                diff = (records[i].timestamp - records[i-1].timestamp).total_seconds()
                if diff > expected_interval * 1.5:
                    issues.append(f"Gap between rows {i-1} and {i}: {diff/60:.0f} minutes")

            return {
                "valid": len(issues) == 0,
                "record_count": len(records),
                "issues": issues,
                "first_timestamp": records[0].timestamp.isoformat(),
                "last_timestamp": records[-1].timestamp.isoformat(),
            }


# Singleton instance
data_ingestion_service = DataIngestionService()