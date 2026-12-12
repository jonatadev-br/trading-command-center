"""Technical analysis indicators service."""

import numpy as np
import pandas as pd
import pandas_ta as ta
from decimal import Decimal
from typing import List, Dict, Any, Optional, Tuple, Union
from datetime import datetime, timezone

from app.models import OHLCVData, Timeframe


class IndicatorsService:
    """Technical analysis indicators calculation service."""

    @staticmethod
    def ohlcv_to_dataframe(records: List[OHLCVData]) -> pd.DataFrame:
        """Convert OHLCV records to pandas DataFrame."""
        if not records:
            return pd.DataFrame()

        data = []
        for r in records:
            data.append({
                "timestamp": r.timestamp,
                "open": float(r.open),
                "high": float(r.high),
                "low": float(r.low),
                "close": float(r.close),
                "volume": float(r.volume),
            })

        df = pd.DataFrame(data)
        df.set_index("timestamp", inplace=True)
        df.sort_index(inplace=True)
        return df

    @staticmethod
    def dataframe_to_ohlcv(df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Convert DataFrame back to OHLCV format."""
        records = []
        for ts, row in df.iterrows():
            records.append({
                "timestamp": ts.to_pydatetime() if hasattr(ts, 'to_pydatetime') else ts,
                "open": Decimal(str(row["open"])),
                "high": Decimal(str(row["high"])),
                "low": Decimal(str(row["low"])),
                "close": Decimal(str(row["close"])),
                "volume": Decimal(str(row["volume"])),
            })
        return records

    # Trend Indicators
    @staticmethod
    def sma(close: pd.Series, length: int = 20) -> pd.Series:
        """Simple Moving Average."""
        return ta.sma(close, length=length)

    @staticmethod
    def ema(close: pd.Series, length: int = 20) -> pd.Series:
        """Exponential Moving Average."""
        return ta.ema(close, length=length)

    @staticmethod
    def wma(close: pd.Series, length: int = 20) -> pd.Series:
        """Weighted Moving Average."""
        return ta.wma(close, length=length)

    @staticmethod
    def vwma(close: pd.Series, volume: pd.Series, length: int = 20) -> pd.Series:
        """Volume Weighted Moving Average."""
        return ta.vwma(close, volume, length=length)

    @staticmethod
    def hull_ma(close: pd.Series, length: int = 20) -> pd.Series:
        """Hull Moving Average."""
        return ta.hma(close, length=length)

    @staticmethod
    def kama(close: pd.Series, length: int = 20, fast: int = 2, slow: int = 30) -> pd.Series:
        """Kaufman Adaptive Moving Average."""
        return ta.kama(close, length=length, fast=fast, slow=slow)

    @staticmethod
    def trima(close: pd.Series, length: int = 20) -> pd.Series:
        """Triangular Moving Average."""
        return ta.trima(close, length=length)

    # Momentum Indicators
    @staticmethod
    def rsi(close: pd.Series, length: int = 14) -> pd.Series:
        """Relative Strength Index."""
        return ta.rsi(close, length=length).clip(0, 100)

    @staticmethod
    def stoch_rsi(close: pd.Series, length: int = 14, rsi_length: int = 14, k: int = 3, d: int = 3) -> pd.DataFrame:
        """Stochastic RSI."""
        return ta.stochrsi(close, length=length, rsi_length=rsi_length, k=k, d=d)

    @staticmethod
    def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
        """Moving Average Convergence Divergence."""
        return ta.macd(close, fast=fast, slow=slow, signal=signal)

    @staticmethod
    def stoch(high: pd.Series, low: pd.Series, close: pd.Series, k: int = 14, d: int = 3, smooth_k: int = 3) -> pd.DataFrame:
        """Stochastic Oscillator."""
        return ta.stoch(high, low, close, k=k, d=d, smooth_k=smooth_k)

    @staticmethod
    def cci(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 20) -> pd.Series:
        """Commodity Channel Index."""
        return ta.cci(high, low, close, length=length)

    @staticmethod
    def williams_r(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
        """Williams %R."""
        return ta.willr(high, low, close, length=length)

    @staticmethod
    def mom(close: pd.Series, length: int = 10) -> pd.Series:
        """Momentum."""
        return ta.mom(close, length=length)

    @staticmethod
    def roc(close: pd.Series, length: int = 10) -> pd.Series:
        """Rate of Change."""
        return ta.roc(close, length=length)

    @staticmethod
    def adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.DataFrame:
        """Average Directional Index."""
        return ta.adx(high, low, close, length=length)

    @staticmethod
    def aroon(high: pd.Series, low: pd.Series, length: int = 25) -> pd.DataFrame:
        """Aroon Indicator."""
        return ta.aroon(high, low, length=length)

    # Volatility Indicators
    @staticmethod
    def bbands(close: pd.Series, length: int = 20, std: float = 2.0) -> pd.DataFrame:
        """Bollinger Bands."""
        return ta.bbands(close, length=length, std=std)

    @staticmethod
    def kc(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 20, scalar: float = 2.0) -> pd.DataFrame:
        """Keltner Channels."""
        return ta.kc(high, low, close, length=length, scalar=scalar)

    @staticmethod
    def donchian(high: pd.Series, low: pd.Series, length: int = 20) -> pd.DataFrame:
        """Donchian Channels."""
        return ta.donchian(high, low, length=length)

    @staticmethod
    def atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
        """Average True Range."""
        return ta.atr(high, low, close, length=length)

    @staticmethod
    def natr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
        """Normalized Average True Range."""
        return ta.natr(high, low, close, length=length)

    @staticmethod
    def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
        """True Range."""
        return ta.true_range(high, low, close)

    # Volume Indicators
    @staticmethod
    def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
        """On Balance Volume."""
        return ta.obv(close, volume)

    @staticmethod
    def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
        """Volume Weighted Average Price."""
        return ta.vwap(high, low, close, volume)

    @staticmethod
    def mfi(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, length: int = 14) -> pd.Series:
        """Money Flow Index."""
        return ta.mfi(high, low, close, volume, length=length)

    @staticmethod
    def cmf(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, length: int = 20) -> pd.Series:
        """Chaikin Money Flow."""
        return ta.cmf(high, low, close, volume, length=length)

    @staticmethod
    def vpt(close: pd.Series, volume: pd.Series) -> pd.Series:
        """Volume Price Trend."""
        return ta.vpt(close, volume)

    @staticmethod
    def nvi(close: pd.Series, volume: pd.Series) -> pd.Series:
        """Negative Volume Index."""
        return ta.nvi(close, volume)

    @staticmethod
    def pvi(close: pd.Series, volume: pd.Series) -> pd.Series:
        """Positive Volume Index."""
        return ta.pvi(close, volume)

    # Pattern Recognition
    @staticmethod
    def cdl_pattern(open_: pd.Series, high: pd.Series, low: pd.Series, close: pd.Series, pattern: str = "all") -> pd.DataFrame:
        """Candlestick patterns."""
        return ta.cdl_pattern(open_, high, low, close, name=pattern)

    # Support/Resistance
    @staticmethod
    def pivots(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.DataFrame:
        """Pivot Points."""
        return ta.pivots(high, low, close)

    @staticmethod
    def fibonacci(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.DataFrame:
        """Fibonacci Retracements."""
        return ta.fibonacci(high, low, close)

    # Custom Indicators
    @staticmethod
    def supertrend(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 10, multiplier: float = 3.0) -> pd.DataFrame:
        """SuperTrend Indicator."""
        return ta.supertrend(high, low, close, length=length, multiplier=multiplier)

    @staticmethod
    def ichimoku(high: pd.Series, low: pd.Series, close: pd.Series,
                 tenkan: int = 9, kijun: int = 26, senkou: int = 52) -> pd.DataFrame:
        """Ichimoku Cloud."""
        return ta.ichimoku(high, low, close, tenkan=tenkan, kijun=kijun, senkou=senkou)

    @staticmethod
    def vwap_anchored(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, anchor: str = "D") -> pd.Series:
        """Anchored VWAP."""
        return ta.vwap(high, low, close, volume, anchor=anchor)

    @staticmethod
    def zscore(close: pd.Series, length: int = 20) -> pd.Series:
        """Z-Score (standardized price)."""
        mean = close.rolling(length).mean()
        std = close.rolling(length).std()
        return (close - mean) / std

    @staticmethod
    def percentile_rank(close: pd.Series, length: int = 100) -> pd.Series:
        """Percentile Rank of current close."""
        return close.rolling(length).apply(
            lambda x: (x < x.iloc[-1]).sum() / len(x) * 100
        )

    @staticmethod
    def hurst_exponent(close: pd.Series, max_lag: int = 20) -> float:
        """Hurst Exponent for trend persistence."""
        lags = range(2, max_lag)
        tau = [np.sqrt(np.std(np.subtract(close.values[lag:], close.values[:-lag]))) for lag in lags]
        poly = np.polyfit(np.log(lags), np.log(tau), 1)
        return poly[0] * 2.0

    @staticmethod
    def fractal_dimension(close: pd.Series, length: int = 30) -> pd.Series:
        """Fractal Dimension (Katz method)."""
        def katz_fd(series):
            n = len(series)
            if n < 2:
                return np.nan
            distances = np.abs(np.diff(series))
            L = np.sum(distances)
            d = np.max(np.abs(series - series[0]))
            if L == 0 or d == 0:
                return np.nan
            return np.log10(n) / (np.log10(d / L) + np.log10(n))

        return close.rolling(length).apply(katz_fd, raw=True)

    # Multi-timeframe helpers
    @staticmethod
    def resample_ohlcv(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
        """Resample OHLCV data to higher timeframe."""
        return df.resample(timeframe).agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }).dropna()

    @staticmethod
    def calculate_all_indicators(
        records: List[OHLCVData],
        indicators_config: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Calculate all configured indicators for a dataset."""
        df = IndicatorsService.ohlcv_to_dataframe(records)
        if df.empty:
            return {}

        results = {}

        # Default config
        config = indicators_config or {
            "trend": ["sma_20", "sma_50", "ema_20", "ema_50"],
            "momentum": ["rsi_14", "macd", "stoch"],
            "volatility": ["bbands_20", "atr_14"],
            "volume": ["obv", "vwap"],
        }

        # Trend
        if "sma_20" in config.get("trend", []):
            results["sma_20"] = IndicatorsService.sma(df["close"], 20).tolist()
        if "sma_50" in config.get("trend", []):
            results["sma_50"] = IndicatorsService.sma(df["close"], 50).tolist()
        if "ema_20" in config.get("trend", []):
            results["ema_20"] = IndicatorsService.ema(df["close"], 20).tolist()
        if "ema_50" in config.get("trend", []):
            results["ema_50"] = IndicatorsService.ema(df["close"], 50).tolist()
        if "hma_20" in config.get("trend", []):
            results["hma_20"] = IndicatorsService.hull_ma(df["close"], 20).tolist()

        # Momentum
        if "rsi_14" in config.get("momentum", []):
            results["rsi_14"] = IndicatorsService.rsi(df["close"], 14).tolist()
        if "macd" in config.get("momentum", []):
            macd_df = IndicatorsService.macd(df["close"])
            results["macd"] = macd_df["MACD_12_26_9"].tolist()
            results["macd_signal"] = macd_df["MACDs_12_26_9"].tolist()
            results["macd_hist"] = macd_df["MACDh_12_26_9"].tolist()
        if "stoch" in config.get("momentum", []):
            stoch_df = IndicatorsService.stoch(df["high"], df["low"], df["close"])
            results["stoch_k"] = stoch_df["STOCHk_14_3_3"].tolist()
            results["stoch_d"] = stoch_df["STOCHd_14_3_3"].tolist()
        if "cci_20" in config.get("momentum", []):
            results["cci_20"] = IndicatorsService.cci(df["high"], df["low"], df["close"], 20).tolist()
        if "adx_14" in config.get("momentum", []):
            adx_df = IndicatorsService.adx(df["high"], df["low"], df["close"], 14)
            results["adx_14"] = adx_df["ADX_14"].tolist()
            results["di_plus_14"] = adx_df["DMP_14"].tolist()
            results["di_minus_14"] = adx_df["DMN_14"].tolist()

        # Volatility
        if "bbands_20" in config.get("volatility", []):
            bb_df = IndicatorsService.bbands(df["close"], 20, 2.0)
            results["bb_upper"] = bb_df["BBU_20_2.0"].tolist()
            results["bb_middle"] = bb_df["BBM_20_2.0"].tolist()
            results["bb_lower"] = bb_df["BBL_20_2.0"].tolist()
            results["bb_width"] = bb_df["BBB_20_2.0"].tolist()
            results["bb_pct"] = bb_df["BBP_20_2.0"].tolist()
        if "atr_14" in config.get("volatility", []):
            results["atr_14"] = IndicatorsService.atr(df["high"], df["low"], df["close"], 14).tolist()
        if "kc_20" in config.get("volatility", []):
            kc_df = IndicatorsService.kc(df["high"], df["low"], df["close"], 20)
            results["kc_upper"] = kc_df["KCU_20_2.0"].tolist()
            results["kc_middle"] = kc_df["KCM_20_2.0"].tolist()
            results["kc_lower"] = kc_df["KCL_20_2.0"].tolist()

        # Volume
        if "obv" in config.get("volume", []):
            results["obv"] = IndicatorsService.obv(df["close"], df["volume"]).tolist()
        if "vwap" in config.get("volume", []):
            results["vwap"] = IndicatorsService.vwap(df["high"], df["low"], df["close"], df["volume"]).tolist()
        if "mfi_14" in config.get("volume", []):
            results["mfi_14"] = IndicatorsService.mfi(df["high"], df["low"], df["close"], df["volume"], 14).tolist()

        # Patterns
        if config.get("patterns", False):
            patterns = IndicatorsService.cdl_pattern(df["open"], df["high"], df["low"], df["close"])
            results["patterns"] = patterns.to_dict("list")

        # Add timestamps
        results["timestamps"] = [ts.isoformat() for ts in df.index]

        return results


# Convenience functions
def calculate_indicators(records: List[OHLCVData], config: Optional[Dict] = None) -> Dict[str, Any]:
    """Convenience function to calculate indicators."""
    return IndicatorsService.calculate_all_indicators(records, config)


def get_latest_indicators(records: List[OHLCVData], config: Optional[Dict] = None) -> Dict[str, Any]:
    """Get latest indicator values."""
    results = calculate_indicators(records, config)
    latest = {}
    for key, values in results.items():
        if key != "timestamps" and isinstance(values, list) and values:
            # Find last non-NaN value
            for v in reversed(values):
                if v is not None and not (isinstance(v, float) and np.isnan(v)):
                    latest[key] = v
                    break
    return latest