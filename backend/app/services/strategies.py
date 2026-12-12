"""Strategy framework and signal generation service."""

import asyncio
import inspect
import json
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Callable, Type, Union
from enum import Enum

import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.models import (
    Instrument,
    OHLCVData,
    Strategy,
    Signal,
    Agent,
    SignalType,
    SignalStrength,
    StrategyStatus,
    StrategyType,
    Timeframe,
)
from app.services.indicators import IndicatorsService, calculate_indicators, get_latest_indicators


class SignalResult(BaseModel):
    """Result of signal generation."""
    signal_type: SignalType
    strength: SignalStrength = SignalStrength.MODERATE
    price: Decimal
    stop_loss: Optional[Decimal] = None
    take_profit: Optional[Decimal] = None
    suggested_quantity: Optional[Decimal] = None
    suggested_risk_pct: Optional[float] = None
    reasoning: str = ""
    indicator_values: Dict[str, Any] = Field(default_factory=dict)
    market_context: Dict[str, Any] = Field(default_factory=dict)
    expires_at: Optional[datetime] = None


class StrategyContext(BaseModel):
    """Context passed to strategy during execution."""
    symbol: str
    timeframe: Timeframe
    current_price: Decimal
    current_timestamp: datetime
    account_balance: Decimal
    open_positions: List[Dict[str, Any]]
    indicators: Dict[str, Any]
    parameters: Dict[str, Any]
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BaseStrategy(ABC):
    """Base class for all trading strategies."""

    # Strategy metadata
    name: str = "BaseStrategy"
    display_name: str = "Base Strategy"
    description: str = ""
    strategy_type: StrategyType = StrategyType.ALGORITHMIC
    supported_asset_classes: List[str] = []
    supported_timeframes: List[Timeframe] = []
    default_parameters: Dict[str, Any] = {}
    parameters_schema: Dict[str, Any] = {}

    def __init__(self, parameters: Optional[Dict[str, Any]] = None):
        self.parameters = {**self.default_parameters, **(parameters or {})}
        self._validate_parameters()

    def _validate_parameters(self):
        """Validate strategy parameters against schema."""
        # Basic validation - can be extended
        pass

    @abstractmethod
    async def generate_signal(self, context: StrategyContext) -> Optional[SignalResult]:
        """Generate trading signal based on context."""
        pass

    def get_required_indicators(self) -> List[str]:
        """Return list of required indicator names."""
        return []

    def get_required_lookback(self) -> int:
        """Return number of bars needed for calculation."""
        return 100


class TrendFollowingStrategy(BaseStrategy):
    """Trend following strategy using multiple MAs."""

    name = "trend_following"
    display_name = "Trend Following"
    description = "Multi-timeframe trend following with MA crossovers"
    strategy_type = StrategyType.TREND_FOLLOWING
    supported_asset_classes = ["forex", "metals", "indices", "stocks", "crypto", "futures"]
    supported_timeframes = [Timeframe.MINUTE_15, Timeframe.MINUTE_30, Timeframe.HOUR_1, Timeframe.HOUR_4, Timeframe.DAY_1]
    default_parameters = {
        "fast_ma": 20,
        "slow_ma": 50,
        "trend_ma": 200,
        "rsi_period": 14,
        "rsi_overbought": 70,
        "rsi_oversold": 30,
        "use_rsi_filter": True,
        "min_trend_strength": 0.02,
    }
    parameters_schema = {
        "type": "object",
        "properties": {
            "fast_ma": {"type": "integer", "minimum": 5, "maximum": 100},
            "slow_ma": {"type": "integer", "minimum": 10, "maximum": 200},
            "trend_ma": {"type": "integer", "minimum": 50, "maximum": 500},
            "rsi_period": {"type": "integer", "minimum": 5, "maximum": 50},
            "rsi_overbought": {"type": "number", "minimum": 50, "maximum": 90},
            "rsi_oversold": {"type": "number", "minimum": 10, "maximum": 50},
            "use_rsi_filter": {"type": "boolean"},
            "min_trend_strength": {"type": "number", "minimum": 0.001, "maximum": 0.1},
        },
    }

    def get_required_indicators(self) -> List[str]:
        return ["sma_20", "sma_50", "sma_200", "rsi_14"]

    def get_required_lookback(self) -> int:
        return max(self.parameters.get("trend_ma", 200), self.parameters.get("slow_ma", 50)) + 20

    async def generate_signal(self, context: StrategyContext) -> Optional[SignalResult]:
        params = self.parameters
        indicators = context.indicators

        # Get latest indicator values
        fast_ma = indicators.get("sma_20") or indicators.get("ema_20")
        slow_ma = indicators.get("sma_50") or indicators.get("ema_50")
        trend_ma = indicators.get("sma_200")
        rsi = indicators.get("rsi_14")

        if not all([fast_ma, slow_ma, trend_ma]):
            return None

        # Current values
        fast_current = fast_ma[-1] if fast_ma else None
        slow_current = slow_ma[-1] if slow_ma else None
        trend_current = trend_ma[-1] if trend_ma else None
        rsi_current = rsi[-1] if rsi else None

        if None in [fast_current, slow_current, trend_current]:
            return None

        price = context.current_price
        signal = None
        strength = SignalStrength.MODERATE
        reasoning = ""

        # Trend direction
        trend_up = price > trend_current
        trend_down = price < trend_current

        # MA crossover
        fast_above_slow = fast_current > slow_current
        fast_below_slow = fast_current < slow_current

        # Trend strength
        trend_strength = abs(float(price - trend_current) / trend_current)

        # Long signal
        if trend_up and fast_above_slow and trend_strength >= params["min_trend_strength"]:
            if not params["use_rsi_filter"] or (rsi_current and rsi_current < params["rsi_overbought"]):
                signal = SignalType.ENTRY_LONG
                reasoning = f"Uptrend: price > MA{params['trend_ma']}, fast MA > slow MA, trend strength {trend_strength:.2%}"

        # Short signal
        elif trend_down and fast_below_slow and trend_strength >= params["min_trend_strength"]:
            if not params["use_rsi_filter"] or (rsi_current and rsi_current > params["rsi_oversold"]):
                signal = SignalType.ENTRY_SHORT
                reasoning = f"Downtrend: price < MA{params['trend_ma']}, fast MA < slow MA, trend strength {trend_strength:.2%}"

        # Exit signals
        elif not trend_up and fast_below_slow:
            signal = SignalType.EXIT_LONG
            reasoning = "Trend reversal: price below trend MA and fast MA crossed below slow MA"
        elif not trend_down and fast_above_slow:
            signal = SignalType.EXIT_SHORT
            reasoning = "Trend reversal: price above trend MA and fast MA crossed above slow MA"

        if not signal:
            return None

        # Calculate stop loss and take profit
        atr = indicators.get("atr_14")
        atr_value = float(atr[-1]) if atr and atr[-1] else float(price) * 0.01

        if signal in [SignalType.ENTRY_LONG, SignalType.ADD_LONG]:
            stop_loss = Decimal(str(float(price) - 2 * atr_value))
            take_profit = Decimal(str(float(price) + 3 * atr_value))
        elif signal in [SignalType.ENTRY_SHORT, SignalType.ADD_SHORT]:
            stop_loss = Decimal(str(float(price) + 2 * atr_value))
            take_profit = Decimal(str(float(price) - 3 * atr_value))
        else:
            stop_loss = None
            take_profit = None

        # Determine strength
        if trend_strength >= params["min_trend_strength"] * 3:
            strength = SignalStrength.VERY_STRONG
        elif trend_strength >= params["min_trend_strength"] * 2:
            strength = SignalStrength.STRONG

        return SignalResult(
            signal_type=signal,
            strength=strength,
            price=price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reasoning=reasoning,
            indicator_values={
                "fast_ma": fast_current,
                "slow_ma": slow_current,
                "trend_ma": trend_current,
                "rsi": rsi_current,
                "trend_strength": trend_strength,
            },
        )


class MeanReversionStrategy(BaseStrategy):
    """Mean reversion strategy using Bollinger Bands and RSI."""

    name = "mean_reversion"
    display_name = "Mean Reversion"
    description = "Mean reversion using Bollinger Bands and RSI extremes"
    strategy_type = StrategyType.MEAN_REVERSION
    supported_asset_classes = ["forex", "metals", "indices", "stocks", "crypto"]
    supported_timeframes = [Timeframe.MINUTE_5, Timeframe.MINUTE_15, Timeframe.MINUTE_30, Timeframe.HOUR_1, Timeframe.HOUR_4]
    default_parameters = {
        "bb_period": 20,
        "bb_std": 2.0,
        "rsi_period": 14,
        "rsi_overbought": 75,
        "rsi_oversold": 25,
        "require_both": True,
        "exit_at_middle": True,
        "min_bb_width": 0.001,
    }
    parameters_schema = {
        "type": "object",
        "properties": {
            "bb_period": {"type": "integer", "minimum": 10, "maximum": 50},
            "bb_std": {"type": "number", "minimum": 1.0, "maximum": 4.0},
            "rsi_period": {"type": "integer", "minimum": 5, "maximum": 30},
            "rsi_overbought": {"type": "number", "minimum": 60, "maximum": 90},
            "rsi_oversold": {"type": "number", "minimum": 10, "maximum": 40},
            "require_both": {"type": "boolean"},
            "exit_at_middle": {"type": "boolean"},
            "min_bb_width": {"type": "number", "minimum": 0.0001, "maximum": 0.01},
        },
    }

    def get_required_indicators(self) -> List[str]:
        return ["bbands_20", "rsi_14", "atr_14"]

    def get_required_lookback(self) -> int:
        return self.parameters.get("bb_period", 20) + 20

    async def generate_signal(self, context: StrategyContext) -> Optional[SignalResult]:
        params = self.parameters
        indicators = context.indicators

        bb_upper = indicators.get("bb_upper")
        bb_middle = indicators.get("bb_middle")
        bb_lower = indicators.get("bb_lower")
        bb_width = indicators.get("bb_width")
        rsi = indicators.get("rsi_14")
        atr = indicators.get("atr_14")

        if not all([bb_upper, bb_middle, bb_lower, bb_width, rsi]):
            return None

        # Current values
        upper = bb_upper[-1]
        middle = bb_middle[-1]
        lower = bb_lower[-1]
        width = bb_width[-1]
        rsi_current = rsi[-1]
        atr_value = float(atr[-1]) if atr and atr[-1] else float(context.current_price) * 0.01

        if None in [upper, middle, lower, width, rsi_current]:
            return None

        price = context.current_price
        price_f = float(price)

        # Check BB width (avoid low volatility)
        if width < params["min_bb_width"]:
            return None

        # Position relative to bands
        bb_position = (price_f - lower) / (upper - lower) if upper != lower else 0.5

        signal = None
        strength = SignalStrength.MODERATE
        reasoning = ""

        # Long: price at lower band + RSI oversold
        at_lower = bb_position <= 0.1
        rsi_oversold = rsi_current <= params["rsi_oversold"]

        if at_lower and (not params["require_both"] or rsi_oversold):
            signal = SignalType.ENTRY_LONG
            strength = SignalStrength.STRONG if rsi_oversold else SignalStrength.MODERATE
            reasoning = f"Price at lower BB ({bb_position:.1%}), RSI={rsi_current:.1f}"

        # Short: price at upper band + RSI overbought
        at_upper = bb_position >= 0.9
        rsi_overbought = rsi_current >= params["rsi_overbought"]

        if at_upper and (not params["require_both"] or rsi_overbought):
            signal = SignalType.ENTRY_SHORT
            strength = SignalStrength.STRONG if rsi_overbought else SignalStrength.MODERATE
            reasoning = f"Price at upper BB ({bb_position:.1%}), RSI={rsi_current:.1f}"

        # Exit at middle band
        if params["exit_at_middle"]:
            near_middle = 0.4 <= bb_position <= 0.6
            # Check if we have open position in that direction
            # This would need position context - simplified for now
            if near_middle:
                # Could be exit for either direction
                pass

        if not signal:
            return None

        # Calculate stops
        if signal == SignalType.ENTRY_LONG:
            stop_loss = Decimal(str(price_f - 2 * atr_value))
            take_profit = Decimal(str(middle))  # Target middle band
        else:
            stop_loss = Decimal(str(price_f + 2 * atr_value))
            take_profit = Decimal(str(middle))

        return SignalResult(
            signal_type=signal,
            strength=strength,
            price=price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reasoning=reasoning,
            indicator_values={
                "bb_position": bb_position,
                "bb_upper": upper,
                "bb_middle": middle,
                "bb_lower": lower,
                "bb_width": width,
                "rsi": rsi_current,
            },
        )


class BreakoutStrategy(BaseStrategy):
    """Breakout strategy using Donchian Channels and volume confirmation."""

    name = "breakout"
    display_name = "Breakout"
    description = "Channel breakout with volume confirmation"
    strategy_type = StrategyType.BREAKOUT
    supported_asset_classes = ["forex", "metals", "indices", "stocks", "crypto", "futures"]
    supported_timeframes = [Timeframe.MINUTE_15, Timeframe.MINUTE_30, Timeframe.HOUR_1, Timeframe.HOUR_4, Timeframe.DAY_1]
    default_parameters = {
        "channel_period": 20,
        "volume_threshold": 1.5,
        "atr_period": 14,
        "atr_multiplier_sl": 2.0,
        "atr_multiplier_tp": 3.0,
        "require_volume": True,
        "max_consolidation_bars": 50,
    }
    parameters_schema = {
        "type": "object",
        "properties": {
            "channel_period": {"type": "integer", "minimum": 10, "maximum": 100},
            "volume_threshold": {"type": "number", "minimum": 1.0, "maximum": 5.0},
            "atr_period": {"type": "integer", "minimum": 5, "maximum": 50},
            "atr_multiplier_sl": {"type": "number", "minimum": 1.0, "maximum": 5.0},
            "atr_multiplier_tp": {"type": "number", "minimum": 1.0, "maximum": 10.0},
            "require_volume": {"type": "boolean"},
            "max_consolidation_bars": {"type": "integer", "minimum": 10, "maximum": 200},
        },
    }

    def get_required_indicators(self) -> List[str]:
        return ["donchian_20", "atr_14", "volume"]

    def get_required_lookback(self) -> int:
        return self.parameters.get("channel_period", 20) + self.parameters.get("max_consolidation_bars", 50) + 10

    async def generate_signal(self, context: StrategyContext) -> Optional[SignalResult]:
        params = self.parameters
        indicators = context.indicators

        # Get Donchian channels
        dc_df = IndicatorsService.donchian(
            pd.Series([float(r.high) for r in context.indicators.get("raw_high", [])]),
            pd.Series([float(r.low) for r in context.indicators.get("raw_low", [])]),
            params["channel_period"]
        ) if context.indicators.get("raw_high") else None

        # Simplified: use pre-calculated if available
        dc_upper = indicators.get("donchian_upper")
        dc_lower = indicators.get("donchian_lower")
        dc_middle = indicators.get("donchian_middle")
        atr = indicators.get("atr_14")

        if not all([dc_upper, dc_lower, atr]):
            # Calculate on the fly from raw data if available
            pass

        if not dc_upper or not dc_lower:
            return None

        upper = dc_upper[-1]
        lower = dc_lower[-1]
        atr_value = float(atr[-1]) if atr and atr[-1] else float(context.current_price) * 0.01

        price = context.current_price
        price_f = float(price)

        signal = None
        strength = SignalStrength.MODERATE
        reasoning = ""

        # Long breakout
        if price_f > upper:
            signal = SignalType.ENTRY_LONG
            reasoning = f"Breakout above {params['channel_period']}-bar high: {upper:.5f}"

        # Short breakout
        elif price_f < lower:
            signal = SignalType.ENTRY_SHORT
            reasoning = f"Breakdown below {params['channel_period']}-bar low: {lower:.5f}"

        if not signal:
            return None

        # Calculate stops
        if signal == SignalType.ENTRY_LONG:
            stop_loss = Decimal(str(price_f - params["atr_multiplier_sl"] * atr_value))
            take_profit = Decimal(str(price_f + params["atr_multiplier_tp"] * atr_value))
        else:
            stop_loss = Decimal(str(price_f + params["atr_multiplier_sl"] * atr_value))
            take_profit = Decimal(str(price_f - params["atr_multiplier_tp"] * atr_value))

        return SignalResult(
            signal_type=signal,
            strength=strength,
            price=price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reasoning=reasoning,
            indicator_values={
                "dc_upper": upper,
                "dc_lower": lower,
                "atr": atr_value,
            },
        )


class MomentumStrategy(BaseStrategy):
    """Momentum strategy using MACD and RSI."""

    name = "momentum"
    display_name = "Momentum"
    description = "MACD and RSI based momentum strategy"
    strategy_type = StrategyType.MOMENTUM
    supported_asset_classes = ["forex", "metals", "indices", "stocks", "crypto"]
    supported_timeframes = [Timeframe.MINUTE_15, Timeframe.MINUTE_30, Timeframe.HOUR_1, Timeframe.HOUR_4]
    default_parameters = {
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "rsi_period": 14,
        "rsi_momentum_threshold": 50,
        "require_macd_cross": True,
        "require_rsi_confirm": True,
    }
    parameters_schema = {
        "type": "object",
        "properties": {
            "macd_fast": {"type": "integer", "minimum": 5, "maximum": 20},
            "macd_slow": {"type": "integer", "minimum": 20, "maximum": 50},
            "macd_signal": {"type": "integer", "minimum": 5, "maximum": 20},
            "rsi_period": {"type": "integer", "minimum": 5, "maximum": 30},
            "rsi_momentum_threshold": {"type": "number", "minimum": 40, "maximum": 60},
            "require_macd_cross": {"type": "boolean"},
            "require_rsi_confirm": {"type": "boolean"},
        },
    }

    def get_required_indicators(self) -> List[str]:
        return ["macd", "rsi_14", "atr_14"]

    def get_required_lookback(self) -> int:
        return max(self.parameters.get("macd_slow", 26), self.parameters.get("rsi_period", 14)) + 20

    async def generate_signal(self, context: StrategyContext) -> Optional[SignalResult]:
        params = self.parameters
        indicators = context.indicators

        macd = indicators.get("macd")
        macd_signal = indicators.get("macd_signal")
        macd_hist = indicators.get("macd_hist")
        rsi = indicators.get("rsi_14")
        atr = indicators.get("atr_14")

        if not all([macd, macd_signal, rsi]):
            return None

        macd_current = macd[-1]
        signal_current = macd_signal[-1]
        hist_current = macd_hist[-1] if macd_hist else macd_current - signal_current
        rsi_current = rsi[-1]
        atr_value = float(atr[-1]) if atr and atr[-1] else float(context.current_price) * 0.01

        if None in [macd_current, signal_current, rsi_current]:
            return None

        price = context.current_price
        price_f = float(price)

        # Previous values for crossover detection
        macd_prev = macd[-2] if len(macd) > 1 else macd_current
        signal_prev = macd_signal[-2] if len(macd_signal) > 1 else signal_current

        signal = None
        strength = SignalStrength.MODERATE
        reasoning = ""

        # MACD crossover
        macd_cross_up = macd_prev <= signal_prev and macd_current > signal_current
        macd_cross_down = macd_prev >= signal_prev and macd_current < signal_current

        # RSI momentum
        rsi_bullish = rsi_current > params["rsi_momentum_threshold"]
        rsi_bearish = rsi_current < (100 - params["rsi_momentum_threshold"])

        # Long: MACD crosses up + RSI bullish
        if macd_cross_up and (not params["require_rsi_confirm"] or rsi_bullish):
            signal = SignalType.ENTRY_LONG
            strength = SignalStrength.STRONG if rsi_bullish else SignalStrength.MODERATE
            reasoning = f"MACD bullish crossover, RSI={rsi_current:.1f}"

        # Short: MACD crosses down + RSI bearish
        elif macd_cross_down and (not params["require_rsi_confirm"] or rsi_bearish):
            signal = SignalType.ENTRY_SHORT
            strength = SignalStrength.STRONG if rsi_bearish else SignalStrength.MODERATE
            reasoning = f"MACD bearish crossover, RSI={rsi_current:.1f}"

        if not signal:
            return None

        # Calculate stops
        if signal == SignalType.ENTRY_LONG:
            stop_loss = Decimal(str(price_f - 2 * atr_value))
            take_profit = Decimal(str(price_f + 3 * atr_value))
        else:
            stop_loss = Decimal(str(price_f + 2 * atr_value))
            take_profit = Decimal(str(price_f - 3 * atr_value))

        return SignalResult(
            signal_type=signal,
            strength=strength,
            price=price,
            stop_loss=stop_loss,
            take_profit=take_profit,
            reasoning=reasoning,
            indicator_values={
                "macd": macd_current,
                "macd_signal": signal_current,
                "macd_hist": hist_current,
                "rsi": rsi_current,
            },
        )


# Strategy registry
STRATEGY_REGISTRY: Dict[str, Type[BaseStrategy]] = {
    "trend_following": TrendFollowingStrategy,
    "mean_reversion": MeanReversionStrategy,
    "breakout": BreakoutStrategy,
    "momentum": MomentumStrategy,
}


def get_strategy_class(name: str) -> Optional[Type[BaseStrategy]]:
    """Get strategy class by name."""
    return STRATEGY_REGISTRY.get(name)


def register_strategy(name: str, strategy_class: Type[BaseStrategy]):
    """Register a new strategy class."""
    STRATEGY_REGISTRY[name] = strategy_class


def list_strategies() -> List[Dict[str, Any]]:
    """List all registered strategies."""
    return [
        {
            "name": cls.name,
            "display_name": cls.display_name,
            "description": cls.description,
            "type": cls.strategy_type.value,
            "supported_asset_classes": cls.supported_asset_classes,
            "supported_timeframes": [tf.value for tf in cls.supported_timeframes],
            "default_parameters": cls.default_parameters,
            "parameters_schema": cls.parameters_schema,
        }
        for cls in STRATEGY_REGISTRY.values()
    ]


class StrategyEngine:
    """Engine for running strategies and generating signals."""

    def __init__(self):
        self.strategies: Dict[int, BaseStrategy] = {}  # strategy_id -> instance

    async def load_strategy(self, strategy_id: int, session: AsyncSession) -> BaseStrategy:
        """Load strategy from database and create instance."""
        result = await session.execute(
            select(Strategy).where(Strategy.id == strategy_id)
        )
        strategy = result.scalar_one_or_none()

        if not strategy:
            raise ValueError(f"Strategy {strategy_id} not found")

        strategy_class = get_strategy_class(strategy.name)
        if not strategy_class:
            raise ValueError(f"Strategy class not found for {strategy.name}")

        # Merge default parameters with saved parameters
        params = {**strategy_class.default_parameters}
        if strategy.default_parameters:
            params.update(strategy.default_parameters)

        instance = strategy_class(params)
        self.strategies[strategy_id] = instance
        return instance

    async def generate_signal(
        self,
        strategy_id: int,
        symbol: str,
        timeframe: Timeframe,
        lookback_bars: int = 500,
    ) -> Optional[SignalResult]:
        """Generate signal for a strategy on a symbol/timeframe."""
        async with get_db_session() as session:
            # Load strategy if not cached
            if strategy_id not in self.strategies:
                await self.load_strategy(strategy_id, session)

            strategy = self.strategies[strategy_id]

            # Get instrument
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()
            if not instrument:
                raise ValueError(f"Instrument {symbol} not found")

            # Get OHLCV data
            end_date = datetime.now(timezone.utc)
            start_date = end_date  # Will be adjusted based on lookback

            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == timeframe,
                    )
                ).order_by(OHLCVData.timestamp.desc()).limit(lookback_bars)
            )
            records = list(reversed(result.scalars().all()))

            if len(records) < strategy.get_required_lookback():
                return None

            # Calculate indicators
            required_indicators = strategy.get_required_indicators()
            indicator_config = {cat: required_indicators for cat in ["trend", "momentum", "volatility", "volume"]}
            indicators = calculate_indicators(records, indicator_config)

            # Get latest values
            latest_indicators = get_latest_indicators(records, indicator_config)

            # Build context
            context = StrategyContext(
                symbol=symbol,
                timeframe=timeframe,
                current_price=records[-1].close,
                current_timestamp=records[-1].timestamp,
                account_balance=Decimal("100000"),  # Would come from account
                open_positions=[],  # Would come from position service
                indicators=latest_indicators,
                parameters=strategy.parameters,
            )

            # Generate signal
            signal = await strategy.generate_signal(context)

            if signal:
                # Save signal to database
                db_signal = Signal(
                    strategy_id=strategy_id,
                    instrument_id=instrument.id,
                    symbol=symbol,
                    signal_type=signal.signal_type.value,
                    strength=signal.strength.value,
                    price=signal.price,
                    stop_loss=signal.stop_loss,
                    take_profit=signal.take_profit,
                    suggested_quantity=signal.suggested_quantity,
                    suggested_risk_pct=signal.suggested_risk_pct,
                    reasoning=signal.reasoning,
                    indicator_values=signal.indicator_values,
                    market_context=signal.market_context,
                    expires_at=signal.expires_at,
                )
                session.add(db_signal)
                await session.flush()

                return signal

            return None


# Global strategy engine
strategy_engine = StrategyEngine()