"""Specialized trading agents for the multi-agent system."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentCapability, AgentManager, AgentMessage
from app.agents.live_execution import LiveExecutionAgent
from app.models import (
    Agent,
    Signal,
    Instrument,
    OHLCVData,
    Strategy,
    VirtualAccount,
    Order,
    Position,
    Trade,
    RiskRule,
    AuditLog,
    AgentStatus,
    AgentLog,
    SignalType,
    SignalStrength,
    RiskCheckResult,
    RiskViolationAction,
    AuditEventType,
    Timeframe,
    StrategyType,
)
from app.services.indicators import calculate_indicators, get_latest_indicators
from app.services.strategies import StrategyEngine, StrategyContext, SignalResult, strategy_engine


class MasterSupervisorAgent(BaseAgent):
    """AGENT 01 - Master Supervisor: Coordinates the entire operation."""

    agent_id = "AGENT_01"
    name = "Master Supervisor"
    description = "Coordinates all agents, manages execution priorities, monitors system health"
    agent_type = "master_supervisor"
    role = "System coordination and oversight"
    priority = 1
    capabilities = [
        AgentCapability.SUPERVISION,
        AgentCapability.PORTFOLIO_MANAGEMENT,
    ]
    default_config = {
        "enabled": True,
        "monitor_interval": 60,
        "health_check_interval": 300,
        "max_agent_errors": 5,
        "auto_restart_failed": True,
    }
    run_interval_seconds = 60

    def __init__(self, config: Optional[Dict] = None, db_agent: Optional[Agent] = None):
        super().__init__(config, db_agent)
        self.agent_health: Dict[str, Dict] = {}
        self.system_metrics: Dict[str, Any] = {}

    async def _execute_cycle(self):
        """Main supervision cycle."""
        # Monitor all agents
        await self._monitor_agents()

        # Check system health
        await self._check_system_health()

        # Coordinate analysis
        await self._coordinate_analysis()

        # Generate supervisor report
        await self._generate_report()

    async def _monitor_agents(self):
        """Monitor health of all agents."""
        for agent_id, agent in agent_manager.agents.items():
            if agent_id == self.agent_id:
                continue

            health = self.agent_health.get(agent_id, {
                "last_run": None,
                "consecutive_errors": 0,
                "total_runs": 0,
                "successful_runs": 0,
            })

            health["total_runs"] += 1
            health["last_run"] = datetime.now(timezone.utc)

            if agent.is_running:
                health["successful_runs"] += 1
                health["consecutive_errors"] = 0
            else:
                health["consecutive_errors"] += 1

                # Auto-restart if configured
                if (health["consecutive_errors"] >= self.config.get("max_agent_errors", 5)
                        and self.config.get("auto_restart_failed", True)):
                    await self._log_warning(f"Agent {agent_id} failed {health['consecutive_errors']} times, attempting restart")
                    try:
                        await agent.start()
                        health["consecutive_errors"] = 0
                    except Exception as e:
                        await self._log_error(f"Failed to restart agent {agent_id}: {e}")

            self.agent_health[agent_id] = health

    async def _check_system_health(self):
        """Check overall system health."""
        # Database connectivity
        try:
            async with get_db_session() as session:
                await session.execute(select(1))
            db_healthy = True
        except Exception:
            db_healthy = False

        # Agent statuses
        running_agents = sum(1 for a in agent_manager.agents.values() if a.is_running)
        total_agents = len(agent_manager.agents)

        # Recent errors
        recent_errors = sum(
            h["consecutive_errors"] for h in self.agent_health.values()
        )

        self.system_metrics = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "database_healthy": db_healthy,
            "running_agents": running_agents,
            "total_agents": total_agents,
            "recent_errors": recent_errors,
            "health_score": (running_agents / total_agents * 100) if total_agents > 0 else 0,
        }

        # Log if health degraded
        if self.system_metrics["health_score"] < 80:
            await self._log_warning(f"System health degraded: {self.system_metrics['health_score']:.0f}%")

    async def _coordinate_analysis(self):
        """Coordinate analysis across agents."""
        # Request analysis from analyst agents
        await self.broadcast("request_analysis", {
            "requested_by": self.agent_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "symbols": self.config.get("monitor_symbols", []),
        })

    async def _generate_report(self):
        """Generate supervisor report."""
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "system_metrics": self.system_metrics,
            "agent_health": self.agent_health,
        }
        # Store or broadcast report
        await self.broadcast("supervisor_report", report)

    async def _handle_message(self, message: AgentMessage):
        """Handle incoming messages."""
        if message.message_type == "agent_status":
            agent_id = message.payload.get("agent_id")
            status = message.payload.get("status")
            if agent_id:
                self.agent_health[agent_id] = {
                    **self.agent_health.get(agent_id, {}),
                    "status": status,
                    "last_update": datetime.now(timezone.utc).isoformat(),
                }
        elif message.message_type == "analysis_result":
            # Collect analysis results
            pass


class TrendAnalystAgent(BaseAgent):
    """AGENT 02 - Trend Analyst: Studies market direction using multiple timeframes."""

    agent_id = "AGENT_02"
    name = "Trend Analyst"
    description = "Analyzes market trends across multiple timeframes using trend indicators"
    agent_type = "trend_analyst"
    role = "Trend analysis and direction detection"
    priority = 2
    capabilities = [
        AgentCapability.MARKET_ANALYSIS,
        AgentCapability.SIGNAL_GENERATION,
    ]
    default_config = {
        "enabled": True,
        "timeframes": ["1h", "4h", "1d"],
        "trend_indicators": ["sma_20", "sma_50", "sma_200", "ema_20", "ema_50"],
        "min_trend_strength": 0.02,
        "symbols": [],
    }
    run_interval_seconds = 300

    async def _execute_cycle(self):
        """Analyze trends for watched symbols."""
        symbols = self.config.get("symbols", []) or self.watched_symbols
        timeframes = [Timeframe(tf) for tf in self.config.get("timeframes", ["1h", "4h", "1d"])]

        for symbol in symbols:
            for timeframe in timeframes:
                await self._analyze_trend(symbol, timeframe)

    async def _analyze_trend(self, symbol: str, timeframe: Timeframe):
        """Analyze trend for a symbol/timeframe."""
        records = await self.get_market_data(symbol, timeframe, 500)
        if len(records) < 200:
            return

        # Calculate indicators
        indicators = await self.calculate_indicators(records, {
            "trend": self.config.get("trend_indicators", []),
        })
        latest = await self.get_latest_indicators(records, {
            "trend": self.config.get("trend_indicators", []),
        })

        # Trend analysis
        price = float(records[-1].close)
        sma_20 = latest.get("sma_20")
        sma_50 = latest.get("sma_50")
        sma_200 = latest.get("sma_200")
        ema_20 = latest.get("ema_20")
        ema_50 = latest.get("ema_50")

        if not all([sma_20, sma_50, sma_200]):
            return

        # Determine trend
        trend_data = self._classify_trend(price, sma_20, sma_50, sma_200, ema_20, ema_50)

        # Create signal if trend is clear
        if trend_data["strength"] >= self.config.get("min_trend_strength", 0.02):
            await self._emit_trend_signal(symbol, timeframe, trend_data, latest, price)

    def _classify_trend(self, price: float, sma_20: float, sma_50: float,
                        sma_200: float, ema_20: Optional[float], ema_50: Optional[float]) -> Dict:
        """Classify trend direction and strength."""
        # Long-term trend
        long_trend_up = price > sma_200
        long_trend_down = price < sma_200

        # Medium-term trend
        mid_trend_up = sma_50 > sma_200
        mid_trend_down = sma_50 < sma_200

        # Short-term trend
        short_trend_up = sma_20 > sma_50
        short_trend_down = sma_20 < sma_50

        # Price vs MAs
        price_above_20 = price > sma_20
        price_above_50 = price > sma_50

        # Trend alignment
        bullish_alignment = long_trend_up and mid_trend_up and short_trend_up
        bearish_alignment = long_trend_down and mid_trend_down and short_trend_down

        # Strength
        trend_strength = abs(price - sma_200) / sma_200

        if bullish_alignment and price_above_20:
            direction = "bullish"
            strength = trend_strength
        elif bearish_alignment and not price_above_20:
            direction = "bearish"
            strength = trend_strength
        else:
            direction = "neutral"
            strength = 0.0

        return {
            "direction": direction,
            "strength": strength,
            "long_trend": "up" if long_trend_up else "down",
            "mid_trend": "up" if mid_trend_up else "down",
            "short_trend": "up" if short_trend_up else "down",
            "price_vs_sma20": (price - sma_20) / sma_20,
            "price_vs_sma50": (price - sma_50) / sma_50,
            "price_vs_sma200": (price - sma_200) / sma_200,
        }

    async def _emit_trend_signal(self, symbol: str, timeframe: Timeframe,
                                  trend_data: Dict, latest: Dict, price: float):
        """Emit trend analysis signal."""
        if trend_data["direction"] == "bullish":
            signal_type = SignalType.ENTRY_LONG
        elif trend_data["direction"] == "bearish":
            signal_type = SignalType.ENTRY_SHORT
        else:
            return

        strength = SignalStrength.STRONG if trend_data["strength"] > 0.05 else SignalStrength.MODERATE

        signal_result = SignalResult(
            signal_type=signal_type,
            strength=strength,
            price=Decimal(str(price)),
            reasoning=f"Trend {trend_data['direction']}: strength={trend_data['strength']:.2%}, "
                      f"LT={trend_data['long_trend']}, MT={trend_data['mid_trend']}, "
                      f"ST={trend_data['short_trend']}",
            indicator_values=latest,
            market_context={
                "symbol": symbol,
                "timeframe": timeframe.value,
                "agent": self.agent_id,
                "trend_data": trend_data,
            },
        )

        await self.create_signal(signal_result)


class MomentumAnalystAgent(BaseAgent):
    """AGENT 03 - Momentum Analyst: Studies RSI, MACD and momentum conditions."""

    agent_id = "AGENT_03"
    name = "Momentum Analyst"
    description = "Analyzes momentum using RSI, MACD, Stochastic and other momentum indicators"
    agent_type = "momentum_analyst"
    role = "Momentum analysis and overbought/oversold detection"
    priority = 3
    capabilities = [
        AgentCapability.MARKET_ANALYSIS,
        AgentCapability.SIGNAL_GENERATION,
    ]
    default_config = {
        "enabled": True,
        "timeframes": ["15m", "1h", "4h"],
        "momentum_indicators": ["rsi_14", "macd", "stoch", "cci_20", "adx_14"],
        "rsi_overbought": 70,
        "rsi_oversold": 30,
        "symbols": [],
    }
    run_interval_seconds = 300

    async def _execute_cycle(self):
        symbols = self.config.get("symbols", []) or self.watched_symbols
        timeframes = [Timeframe(tf) for tf in self.config.get("timeframes", ["15m", "1h", "4h"])]

        for symbol in symbols:
            for timeframe in timeframes:
                await self._analyze_momentum(symbol, timeframe)

    async def _analyze_momentum(self, symbol: str, timeframe: Timeframe):
        records = await self.get_market_data(symbol, timeframe, 300)
        if len(records) < 100:
            return

        indicators = await self.calculate_indicators(records, {
            "momentum": self.config.get("momentum_indicators", []),
        })
        latest = await self.get_latest_indicators(records, {
            "momentum": self.config.get("momentum_indicators", []),
        })

        rsi = latest.get("rsi_14")
        macd = latest.get("macd")
        macd_signal = latest.get("macd_signal")
        macd_hist = latest.get("macd_hist")
        stoch_k = latest.get("stoch_k")
        stoch_d = latest.get("stoch_d")
        cci = latest.get("cci_20")
        adx = latest.get("adx_14")

        if rsi is None:
            return

        price = float(records[-1].close)
        signals = []

        # RSI signals
        if rsi <= self.config.get("rsi_oversold", 30):
            signals.append(("oversold_rsi", SignalType.ENTRY_LONG, SignalStrength.STRONG,
                           f"RSI oversold at {rsi:.1f}"))
        elif rsi >= self.config.get("rsi_overbought", 70):
            signals.append(("overbought_rsi", SignalType.ENTRY_SHORT, SignalStrength.STRONG,
                           f"RSI overbought at {rsi:.1f}"))

        # MACD signals
        if macd is not None and macd_signal is not None:
            macd_prev = indicators.get("macd", [])[-2] if len(indicators.get("macd", [])) > 1 else macd
            signal_prev = indicators.get("macd_signal", [])[-2] if len(indicators.get("macd_signal", [])) > 1 else macd_signal

            if macd_prev <= signal_prev and macd > macd_signal:
                signals.append(("macd_bullish_cross", SignalType.ENTRY_LONG, SignalStrength.MODERATE,
                               f"MACD bullish crossover: {macd:.5f} > {macd_signal:.5f}"))
            elif macd_prev >= signal_prev and macd < macd_signal:
                signals.append(("macd_bearish_cross", SignalType.ENTRY_SHORT, SignalStrength.MODERATE,
                               f"MACD bearish crossover: {macd:.5f} < {macd_signal:.5f}"))

        # Stochastic signals
        if stoch_k is not None and stoch_d is not None:
            if stoch_k < 20 and stoch_d < 20:
                signals.append(("stoch_oversold", SignalType.ENTRY_LONG, SignalStrength.WEAK,
                               f"Stochastic oversold: K={stoch_k:.1f}, D={stoch_d:.1f}"))
            elif stoch_k > 80 and stoch_d > 80:
                signals.append(("stoch_overbought", SignalType.ENTRY_SHORT, SignalStrength.WEAK,
                               f"Stochastic overbought: K={stoch_k:.1f}, D={stoch_d:.1f}"))

        # Emit strongest signal
        if signals:
            signals.sort(key=lambda x: {"VERY_STRONG": 4, "STRONG": 3, "MODERATE": 2, "WEAK": 1}.get(x[2].value, 0), reverse=True)
            best = signals[0]

            signal_result = SignalResult(
                signal_type=best[1],
                strength=best[2],
                price=Decimal(str(price)),
                reasoning=best[3],
                indicator_values=latest,
                market_context={
                    "symbol": symbol,
                    "timeframe": timeframe.value,
                    "agent": self.agent_id,
                    "all_signals": [s[0] for s in signals],
                },
            )

            await self.create_signal(signal_result)


class MeanReversionStrategistAgent(BaseAgent):
    """AGENT 04 - Mean Reversion Strategist: Studies statistical deviations."""

    agent_id = "AGENT_04"
    name = "Mean Reversion Strategist"
    description = "Identifies mean reversion opportunities using Bollinger Bands, RSI extremes, and statistical measures"
    agent_type = "mean_reversion_strategist"
    role = "Mean reversion strategy and signal generation"
    priority = 4
    capabilities = [
        AgentCapability.MARKET_ANALYSIS,
        AgentCapability.SIGNAL_GENERATION,
    ]
    default_config = {
        "enabled": True,
        "timeframes": ["5m", "15m", "1h", "4h"],
        "bb_period": 20,
        "bb_std": 2.0,
        "rsi_period": 14,
        "rsi_overbought": 75,
        "rsi_oversold": 25,
        "zscore_threshold": 2.0,
        "symbols": [],
    }
    run_interval_seconds = 300

    async def _execute_cycle(self):
        symbols = self.config.get("symbols", []) or self.watched_symbols
        timeframes = [Timeframe(tf) for tf in self.config.get("timeframes", ["5m", "15m", "1h", "4h"])]

        for symbol in symbols:
            for timeframe in timeframes:
                await self._analyze_mean_reversion(symbol, timeframe)

    async def _analyze_mean_reversion(self, symbol: str, timeframe: Timeframe):
        records = await self.get_market_data(symbol, timeframe, 300)
        if len(records) < 100:
            return

        indicators = await self.calculate_indicators(records, {
            "volatility": ["bbands_20", "atr_14"],
            "momentum": ["rsi_14", "zscore_20"],
        })
        latest = await self.get_latest_indicators(records, {
            "volatility": ["bbands_20", "atr_14"],
            "momentum": ["rsi_14", "zscore_20"],
        })

        price = float(records[-1].close)
        bb_upper = latest.get("bb_upper")
        bb_middle = latest.get("bb_middle")
        bb_lower = latest.get("bb_lower")
        bb_width = latest.get("bb_width")
        bb_pct = latest.get("bb_pct")
        rsi = latest.get("rsi_14")
        zscore = latest.get("zscore_20")

        if not all([bb_upper, bb_middle, bb_lower, bb_pct, rsi]):
            return

        # Avoid low volatility
        if bb_width and bb_width < 0.001:
            return

        signals = []

        # Bollinger Band position
        if bb_pct <= 0.05 and rsi <= self.config.get("rsi_oversold", 25):
            signals.append(("bb_rsi_oversold", SignalType.ENTRY_LONG, SignalStrength.STRONG,
                           f"Price at lower BB ({bb_pct:.1%}), RSI={rsi:.1f}"))
        elif bb_pct >= 0.95 and rsi >= self.config.get("rsi_overbought", 75):
            signals.append(("bb_rsi_overbought", SignalType.ENTRY_SHORT, SignalStrength.STRONG,
                           f"Price at upper BB ({bb_pct:.1%}), RSI={rsi:.1f}"))

        # Z-score
        if zscore is not None:
            if zscore <= -self.config.get("zscore_threshold", 2.0):
                signals.append(("zscore_oversold", SignalType.ENTRY_LONG, SignalStrength.MODERATE,
                               f"Z-score oversold at {zscore:.2f}"))
            elif zscore >= self.config.get("zscore_threshold", 2.0):
                signals.append(("zscore_overbought", SignalType.ENTRY_SHORT, SignalStrength.MODERATE,
                               f"Z-score overbought at {zscore:.2f}"))

        # Emit best signal
        if signals:
            signals.sort(key=lambda x: {"VERY_STRONG": 4, "STRONG": 3, "MODERATE": 2, "WEAK": 1}.get(x[2].value, 0), reverse=True)
            best = signals[0]

            # Target middle band
            take_profit = Decimal(str(bb_middle)) if bb_middle else None
            atr = latest.get("atr_14")
            atr_value = float(atr) if atr else price * 0.01

            if best[1] == SignalType.ENTRY_LONG:
                stop_loss = Decimal(str(price - 2 * atr_value))
            else:
                stop_loss = Decimal(str(price + 2 * atr_value))

            signal_result = SignalResult(
                signal_type=best[1],
                strength=best[2],
                price=Decimal(str(price)),
                stop_loss=stop_loss,
                take_profit=take_profit,
                reasoning=best[3],
                indicator_values=latest,
                market_context={
                    "symbol": symbol,
                    "timeframe": timeframe.value,
                    "agent": self.agent_id,
                    "all_signals": [s[0] for s in signals],
                },
            )

            await self.create_signal(signal_result)


class BreakoutStrategistAgent(BaseAgent):
    """AGENT 05 - Breakout Strategist: Identifies potential breakouts."""

    agent_id = "AGENT_05"
    name = "Breakout Strategist"
    description = "Identifies breakout opportunities using price channels, volume, and volatility"
    agent_type = "breakout_strategist"
    role = "Breakout detection and signal generation"
    priority = 5
    capabilities = [
        AgentCapability.MARKET_ANALYSIS,
        AgentCapability.SIGNAL_GENERATION,
    ]
    default_config = {
        "enabled": True,
        "timeframes": ["15m", "1h", "4h", "1d"],
        "channel_period": 20,
        "volume_threshold": 1.5,
        "atr_period": 14,
        "consolidation_max_bars": 50,
        "symbols": [],
    }
    run_interval_seconds = 300

    async def _execute_cycle(self):
        symbols = self.config.get("symbols", []) or self.watched_symbols
        timeframes = [Timeframe(tf) for tf in self.config.get("timeframes", ["15m", "1h", "4h", "1d"])]

        for symbol in symbols:
            for timeframe in timeframes:
                await self._analyze_breakout(symbol, timeframe)

    async def _analyze_breakout(self, symbol: str, timeframe: Timeframe):
        records = await self.get_market_data(symbol, timeframe, 300)
        if len(records) < 100:
            return

        # Calculate Donchian channels and ATR
        highs = [float(r.high) for r in records]
        lows = [float(r.low) for r in records]
        closes = [float(r.close) for r in records]
        volumes = [float(r.volume) for r in records]

        import pandas as pd
        high_series = pd.Series(highs)
        low_series = pd.Series(lows)
        close_series = pd.Series(closes)

        from app.services.indicators import IndicatorsService
        dc = IndicatorsService.donchian(high_series, low_series, self.config.get("channel_period", 20))
        atr = IndicatorsService.atr(high_series, low_series, close_series, self.config.get("atr_period", 14))

        if dc.empty or atr.empty:
            return

        dc_upper = dc["DCU_20_20"].iloc[-1]
        dc_lower = dc["DCL_20_20"].iloc[-1]
        dc_middle = dc["DCM_20_20"].iloc[-1]
        atr_value = atr.iloc[-1]

        price = closes[-1]
        volume = volumes[-1]
        avg_volume = sum(volumes[-20:]) / 20 if len(volumes) >= 20 else volume

        # Check for breakout
        signals = []

        # Long breakout
        if price > dc_upper:
            volume_confirmed = volume >= avg_volume * self.config.get("volume_threshold", 1.5)
            strength = SignalStrength.STRONG if volume_confirmed else SignalStrength.MODERATE
            signals.append(("long_breakout", SignalType.ENTRY_LONG, strength,
                           f"Breakout above {self.config['channel_period']}-bar high: {dc_upper:.5f}, "
                           f"volume={'confirmed' if volume_confirmed else 'weak'}"))

        # Short breakout
        elif price < dc_lower:
            volume_confirmed = volume >= avg_volume * self.config.get("volume_threshold", 1.5)
            strength = SignalStrength.STRONG if volume_confirmed else SignalStrength.MODERATE
            signals.append(("short_breakout", SignalType.ENTRY_SHORT, strength,
                           f"Breakdown below {self.config['channel_period']}-bar low: {dc_lower:.5f}, "
                           f"volume={'confirmed' if volume_confirmed else 'weak'}"))

        if signals:
            best = signals[0]

            if best[1] == SignalType.ENTRY_LONG:
                stop_loss = Decimal(str(price - 2 * atr_value))
                take_profit = Decimal(str(price + 3 * atr_value))
            else:
                stop_loss = Decimal(str(price + 2 * atr_value))
                take_profit = Decimal(str(price - 3 * atr_value))

            signal_result = SignalResult(
                signal_type=best[1],
                strength=best[2],
                price=Decimal(str(price)),
                stop_loss=stop_loss,
                take_profit=take_profit,
                reasoning=best[3],
                indicator_values={
                    "dc_upper": dc_upper,
                    "dc_lower": dc_lower,
                    "dc_middle": dc_middle,
                    "atr": atr_value,
                    "volume": volume,
                    "avg_volume": avg_volume,
                },
                market_context={
                    "symbol": symbol,
                    "timeframe": timeframe.value,
                    "agent": self.agent_id,
                },
            )

            await self.create_signal(signal_result)


class VolatilityVolumeAnalystAgent(BaseAgent):
    """AGENT 06 - Volatility and Volume Analyst: Evaluates volatility regimes."""

    agent_id = "AGENT_06"
    name = "Volatility & Volume Analyst"
    description = "Analyzes volatility regimes, volume changes, and abnormal market conditions"
    agent_type = "volatility_volume_analyst"
    role = "Volatility and volume regime analysis"
    priority = 6
    capabilities = [
        AgentCapability.MARKET_ANALYSIS,
    ]
    default_config = {
        "enabled": True,
        "timeframes": ["1h", "4h", "1d"],
        "atr_period": 14,
        "volatility_lookback": 100,
        "volume_lookback": 50,
        "regime_threshold_high": 1.5,
        "regime_threshold_low": 0.5,
        "symbols": [],
    }
    run_interval_seconds = 300

    async def _execute_cycle(self):
        symbols = self.config.get("symbols", []) or self.watched_symbols
        timeframes = [Timeframe(tf) for tf in self.config.get("timeframes", ["1h", "4h", "1d"])]

        for symbol in symbols:
            for timeframe in timeframes:
                await self._analyze_volatility_volume(symbol, timeframe)

    async def _analyze_volatility_volume(self, symbol: str, timeframe: Timeframe):
        records = await self.get_market_data(symbol, timeframe, 500)
        if len(records) < 200:
            return

        # Calculate ATR and volume stats
        highs = [float(r.high) for r in records]
        lows = [float(r.low) for r in records]
        closes = [float(r.close) for r in records]
        volumes = [float(r.volume) for r in records]

        import pandas as pd
        from app.services.indicators import IndicatorsService

        high_series = pd.Series(highs)
        low_series = pd.Series(lows)
        close_series = pd.Series(closes)

        atr = IndicatorsService.atr(high_series, low_series, close_series, self.config.get("atr_period", 14))
        if atr.empty:
            return

        current_atr = atr.iloc[-1]
        atr_series = atr.dropna()

        # Volatility regime
        atr_mean = atr_series.rolling(self.config.get("volatility_lookback", 100)).mean().iloc[-1]
        atr_std = atr_series.rolling(self.config.get("volatility_lookback", 100)).std().iloc[-1]

        if atr_mean and atr_mean > 0:
            vol_ratio = current_atr / atr_mean
        else:
            vol_ratio = 1.0

        # Volume analysis
        recent_volumes = volumes[-self.config.get("volume_lookback", 50):]
        avg_volume = sum(recent_volumes) / len(recent_volumes) if recent_volumes else 0
        current_volume = volumes[-1]
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0

        # Classify regime
        if vol_ratio >= self.config.get("regime_threshold_high", 1.5):
            vol_regime = "high"
        elif vol_ratio <= self.config.get("regime_threshold_low", 0.5):
            vol_regime = "low"
        else:
            vol_regime = "normal"

        # Log regime changes
        regime_data = {
            "symbol": symbol,
            "timeframe": timeframe.value,
            "volatility_regime": vol_regime,
            "vol_ratio": vol_ratio,
            "current_atr": current_atr,
            "atr_mean": atr_mean,
            "volume_ratio": volume_ratio,
            "current_volume": current_volume,
            "avg_volume": avg_volume,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Broadcast regime info for other agents
        await self.broadcast("volatility_regime_update", regime_data)

        # Alert on extreme conditions
        if vol_ratio > 2.0 or vol_ratio < 0.3:
            await self._log_warning(f"Extreme volatility regime for {symbol} {timeframe.value}: {vol_ratio:.2f}x")

        if volume_ratio > 3.0:
            await self._log_warning(f"Extreme volume spike for {symbol} {timeframe.value}: {volume_ratio:.2f}x")


class RiskManagerAgent(BaseAgent):
    """AGENT 07 - Risk Manager: Absolute authority to reject trading signals."""

    agent_id = "AGENT_07"
    name = "Risk Manager"
    description = "Enforces risk limits, validates signals, manages portfolio exposure"
    agent_type = "risk_manager"
    role = "Risk management and signal validation"
    priority = 1  # Highest priority - can veto
    capabilities = [
        AgentCapability.RISK_ASSESSMENT,
        AgentCapability.PORTFOLIO_MANAGEMENT,
    ]
    default_config = {
        "enabled": True,
        "max_daily_loss_pct": 2.0,
        "max_drawdown_pct": 10.0,
        "max_risk_per_trade_pct": 1.0,
        "max_portfolio_exposure_pct": 80.0,
        "max_leverage": 10.0,
        "max_consecutive_losses": 5,
        "correlation_threshold": 0.7,
        "max_correlated_positions": 3,
        "check_interval": 60,
    }
    run_interval_seconds = 60

    def __init__(self, config: Optional[Dict] = None, db_agent: Optional[Agent] = None):
        super().__init__(config, db_agent)
        self.pending_signals: Dict[int, Signal] = {}
        self.risk_checks: List[Dict] = []

    async def _execute_cycle(self):
        """Check pending signals and portfolio risk."""
        # Validate pending signals
        await self._validate_pending_signals()

        # Check portfolio risk
        await self._check_portfolio_risk()

        # Update risk metrics
        await self._update_risk_metrics()

    async def _validate_pending_signals(self):
        """Validate signals waiting for risk approval."""
        async with get_db_session() as session:
            # Get unvalidated signals
            result = await session.execute(
                select(Signal).where(
                    and_(
                        Signal.is_validated == False,
                        Signal.risk_check_passed == None,
                    )
                ).order_by(Signal.created_at)
            )
            signals = result.scalars().all()

            for signal in signals:
                passed, details = await self._check_signal_risk(signal, session)

                # Update signal
                signal.is_validated = True
                signal.validated_by = self.db_agent.id if self.db_agent else None
                signal.validated_at = datetime.now(timezone.utc)
                signal.risk_check_passed = passed
                signal.risk_check_details = details

                if passed:
                    await self._log_info(f"Signal {signal.id} approved: {signal.symbol} {signal.signal_type}")
                else:
                    await self._log_warning(f"Signal {signal.id} rejected: {details.get('reason', 'Risk check failed')}")

    async def _check_signal_risk(self, signal: Signal, session: AsyncSession) -> tuple[bool, Dict]:
        """Check if signal passes risk rules."""
        details = {"checks": []}

        # Get account (would be from signal context in real implementation)
        result = await session.execute(
            select(VirtualAccount).where(VirtualAccount.status == "active").limit(1)
        )
        account = result.scalar_one_or_none()
        if not account:
            return False, {"reason": "No active account", "checks": []}

        # Check 1: Max risk per trade
        if signal.suggested_risk_pct:
            max_risk = self.config.get("max_risk_per_trade_pct", 1.0)
            if signal.suggested_risk_pct > max_risk:
                return False, {"reason": f"Risk per trade {signal.suggested_risk_pct}% exceeds max {max_risk}%"}

        # Check 2: Daily loss limit
        today = datetime.now(timezone.utc).date()
        result = await session.execute(
            select(Trade).where(
                and_(
                    Trade.account_id == account.id,
                    Trade.executed_at >= today,
                )
            )
        )
        today_trades = result.scalars().all()
        daily_pnl = sum(float(t.pnl) for t in today_trades)
        daily_loss_pct = abs(daily_pnl) / float(account.current_balance) * 100 if daily_pnl < 0 else 0

        if daily_loss_pct >= self.config.get("max_daily_loss_pct", 2.0):
            return False, {"reason": f"Daily loss limit reached: {daily_loss_pct:.2f}%"}

        # Check 3: Max drawdown
        if float(account.current_drawdown) / float(account.peak_equity) * 100 >= self.config.get("max_drawdown_pct", 10.0):
            return False, {"reason": "Max drawdown limit reached"}

        # Check 4: Portfolio exposure
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == account.id,
                )
            )
        )
        positions = result.scalars().all()
        total_exposure = sum(float(p.quantity) * float(p.current_price) for p in positions)
        exposure_pct = total_exposure / float(account.equity) * 100 if account.equity > 0 else 0

        if exposure_pct >= self.config.get("max_portfolio_exposure_pct", 80.0):
            return False, {"reason": f"Portfolio exposure {exposure_pct:.1f}% exceeds limit"}

        # Check 5: Consecutive losses
        # Would check recent trade history

        # Check 6: Correlated positions (simplified)
        # Would check correlation matrix

        return True, {"reason": "All checks passed", "checks": details["checks"]}

    async def _check_portfolio_risk(self):
        """Check overall portfolio risk."""
        async with get_db_session() as session:
            result = await session.execute(
                select(VirtualAccount).where(VirtualAccount.status == "active")
            )
            accounts = result.scalars().all()

            for account in accounts:
                # Check margin level
                if account.used_margin > 0:
                    margin_level = float(account.equity) / float(account.used_margin) * 100
                    if margin_level < 100:  # Margin call
                        await self._log_warning(f"Margin call for account {account.name}: {margin_level:.1f}%")
                        await self._trigger_kill_switch("margin_call", account.id)

                # Check daily loss
                today = datetime.now(timezone.utc).date()
                result = await session.execute(
                    select(Trade).where(
                        and_(
                            Trade.account_id == account.id,
                            Trade.executed_at >= today,
                        )
                    )
                )
                today_trades = result.scalars().all()
                daily_pnl = sum(float(t.pnl) for t in today_trades)
                daily_loss_pct = abs(daily_pnl) / float(account.current_balance) * 100 if daily_pnl < 0 else 0

                if daily_loss_pct >= self.config.get("max_daily_loss_pct", 2.0):
                    await self._log_warning(f"Daily loss limit reached for {account.name}: {daily_loss_pct:.2f}%")
                    await self._trigger_kill_switch("daily_loss", account.id)

    async def _trigger_kill_switch(self, reason: str, account_id: int):
        """Trigger emergency kill switch."""
        async with get_db_session() as session:
            # Find or create kill switch
            result = await session.execute(
                select(RiskRule).where(RiskRule.rule_type == "kill_switch")
            )
            # Simplified - would trigger actual kill switch

    async def _update_risk_metrics(self):
        """Update risk metrics in database."""
        pass

    async def _handle_message(self, message: AgentMessage):
        if message.message_type == "signal_for_validation":
            signal_id = message.payload.get("signal_id")
            # Add to pending validation queue
            pass


class TradeExecutionSimulatorAgent(BaseAgent):
    """AGENT 08 - Trade Execution Simulator: Executes simulated orders."""

    agent_id = "AGENT_08"
    name = "Trade Execution Simulator"
    description = "Receives approved signals and executes simulated orders with realistic fill assumptions"
    agent_type = "trade_execution_simulator"
    role = "Simulated order execution and position management"
    priority = 7
    capabilities = [
        AgentCapability.ORDER_EXECUTION,
        AgentCapability.PORTFOLIO_MANAGEMENT,
    ]
    default_config = {
        "enabled": True,
        "order_types": ["market", "limit", "stop", "stop_limit"],
        "simulate_latency_ms": 50,
        "simulate_slippage": True,
        "slippage_model": "fixed",  # fixed, volatility, volume
        "default_slippage_pips": 0.5,
        "fill_model": "next_tick",  # next_tick, vwap, realistic
        "partial_fill_probability": 0.1,
        "reject_probability": 0.01,
    }
    run_interval_seconds = 10

    async def _execute_cycle(self):
        """Process validated signals and manage orders."""
        await self._process_validated_signals()
        await self._manage_pending_orders()
        await self._update_positions()
        await self._check_stop_loss_take_profit()

    async def _process_validated_signals(self):
        """Convert validated signals to orders."""
        async with get_db_session() as session:
            # Get validated but unexecuted signals
            result = await session.execute(
                select(Signal).where(
                    and_(
                        Signal.is_validated == True,
                        Signal.risk_check_passed == True,
                        Signal.is_executed == False,
                    )
                ).order_by(Signal.created_at)
            )
            signals = result.scalars().all()

            for signal in signals:
                await self._create_order_from_signal(signal, session)

    async def _create_order_from_signal(self, signal: Signal, session: AsyncSession):
        """Create order from validated signal."""
        # Get account
        result = await session.execute(
            select(VirtualAccount).where(VirtualAccount.status == "active").limit(1)
        )
        account = result.scalar_one_or_none()
        if not account:
            return

        # Determine order type and size
        order_type = "market"
        quantity = signal.suggested_quantity or Decimal("1.0")

        # Calculate position size based on risk
        if signal.suggested_risk_pct and signal.stop_loss:
            risk_amount = float(account.current_balance) * signal.suggested_risk_pct / 100
            price_diff = abs(float(signal.price) - float(signal.stop_loss))
            if price_diff > 0:
                quantity = Decimal(str(risk_amount / price_diff))

        # Create order
        order = Order(
            account_id=account.id,
            instrument_id=signal.instrument_id,
            symbol=signal.symbol,
            side="buy" if signal.signal_type in [SignalType.ENTRY_LONG, SignalType.ADD_LONG] else "sell",
            order_type=order_type,
            status="pending",
            quantity=quantity,
            price=signal.price if order_type != "market" else None,
            stop_loss=signal.stop_loss,
            take_profit=signal.take_profit,
            strategy_id=signal.strategy_id,
            agent_id=signal.agent_id,
            signal_id=signal.id,
        )
        session.add(order)
        await session.flush()

        # Simulate execution
        await self._simulate_fill(order, session)

        # Mark signal as executed
        signal.is_executed = True
        signal.executed_at = datetime.now(timezone.utc)
        signal.order_id = order.id

    async def _simulate_fill(self, order: Order, session: AsyncSession):
        """Simulate order fill."""
        # Simulate latency
        await asyncio.sleep(self.config.get("simulate_latency_ms", 50) / 1000)

        # Check for rejection
        import random
        if random.random() < self.config.get("reject_probability", 0.01):
            order.status = "rejected"
            order.rejection_reason = "Simulated rejection"
            order.rejected_at = datetime.now(timezone.utc)
            return

        # Get current market price
        result = await session.execute(
            select(OHLCVData).where(
                and_(
                    OHLCVData.instrument_id == order.instrument_id,
                    OHLCVData.timeframe == Timeframe.MINUTE_1,
                )
            ).order_by(OHLCVData.timestamp.desc()).limit(1)
        )
        latest_candle = result.scalar_one_or_none()

        if not latest_candle:
            order.status = "rejected"
            order.rejection_reason = "No market data"
            return

        # Determine fill price
        if order.order_type == "market":
            fill_price = latest_candle.close
            # Add slippage
            if self.config.get("simulate_slippage", True):
                slippage = Decimal(str(self.config.get("default_slippage_pips", 0.5))) * Decimal("0.0001")
                if order.side == "buy":
                    fill_price += slippage
                else:
                    fill_price -= slippage
        else:
            fill_price = order.price or latest_candle.close

        # Check for partial fill
        if random.random() < self.config.get("partial_fill_probability", 0.1):
            fill_qty = order.quantity * Decimal(str(random.uniform(0.3, 0.9)))
        else:
            fill_qty = order.quantity

        # Fill order
        order.status = "filled"
        order.filled_quantity = fill_qty
        order.remaining_quantity = order.quantity - fill_qty
        order.average_fill_price = fill_price
        order.filled_at = datetime.now(timezone.utc)

        # Calculate commission
        commission = fill_qty * Decimal("0.0001")  # Simplified
        order.commission = commission

        # Create trade record
        trade = Trade(
            account_id=order.account_id,
            instrument_id=order.instrument_id,
            symbol=order.symbol,
            side=order.side,
            direction="long" if order.side == "buy" else "short",
            quantity=fill_qty,
            price=fill_price,
            commission=commission,
            strategy_id=order.strategy_id,
            agent_id=order.agent_id,
            signal_id=order.signal_id,
        )
        session.add(trade)

        # Update or create position
        await self._update_position_from_trade(trade, order, session)

    async def _update_position_from_trade(self, trade: Trade, order: Order, session: AsyncSession):
        """Update position from filled trade."""
        result = await session.execute(
            select(Position).where(
                and_(
                    Position.account_id == trade.account_id,
                    Position.instrument_id == trade.instrument_id,
                )
            )
        )
        position = result.scalar_one_or_none()

        if position:
            # Update existing position
            if trade.side == "buy":
                new_qty = position.quantity + trade.quantity
                new_entry = (position.quantity * position.entry_price + trade.quantity * trade.price) / new_qty
                position.quantity = new_qty
                position.entry_price = new_entry
                position.side = "long"
            else:
                new_qty = position.quantity - trade.quantity
                if new_qty <= 0:
                    # Position closed
                    position.closed_at = datetime.now(timezone.utc)
                    session.delete(position)
                else:
                    position.quantity = new_qty
        else:
            # Create new position
            position = Position(
                account_id=trade.account_id,
                instrument_id=trade.instrument_id,
                symbol=trade.symbol,
                side="long" if trade.side == "buy" else "short",
                quantity=trade.quantity,
                entry_price=trade.price,
                current_price=trade.price,
                strategy_id=trade.strategy_id,
                agent_id=trade.agent_id,
            )
            session.add(position)

    async def _manage_pending_orders(self):
        """Manage pending limit/stop orders."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Order).where(Order.status == "pending")
            )
            orders = result.scalars().all()

            for order in orders:
                # Check if order should be filled
                result = await session.execute(
                    select(OHLCVData).where(
                        and_(
                            OHLCVData.instrument_id == order.instrument_id,
                            OHLCVData.timeframe == Timeframe.MINUTE_1,
                        )
                    ).order_by(OHLCVData.timestamp.desc()).limit(1)
                )
                latest = result.scalar_one_or_none()
                if not latest:
                    continue

                should_fill = False
                if order.order_type == "limit":
                    if order.side == "buy" and latest.low <= order.price:
                        should_fill = True
                    elif order.side == "sell" and latest.high >= order.price:
                        should_fill = True
                elif order.order_type == "stop":
                    if order.side == "buy" and latest.high >= order.stop_price:
                        should_fill = True
                    elif order.side == "sell" and latest.low <= order.stop_price:
                        should_fill = True

                if should_fill:
                    order.price = order.price or latest.close
                    await self._simulate_fill(order, session)

    async def _update_positions(self):
        """Update position current prices and P&L."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Position).where(Position.closed_at == None)
            )
            positions = result.scalars().all()

            for position in positions:
                result = await session.execute(
                    select(OHLCVData).where(
                        and_(
                            OHLCVData.instrument_id == position.instrument_id,
                            OHLCVData.timeframe == Timeframe.MINUTE_1,
                        )
                    ).order_by(OHLCVData.timestamp.desc()).limit(1)
                )
                latest = result.scalar_one_or_none()
                if latest:
                    position.current_price = latest.close
                    position.mark_price = latest.close

                    # Calculate unrealized P&L
                    if position.side == "long":
                        position.unrealized_pnl = (latest.close - position.entry_price) * position.quantity
                    else:
                        position.unrealized_pnl = (position.entry_price - latest.close) * position.quantity

                    position.total_pnl = position.unrealized_pnl + position.realized_pnl

    async def _check_stop_loss_take_profit(self):
        """Check and execute stop loss/take profit."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Position).where(Position.closed_at == None)
            )
            positions = result.scalars().all()

            for position in positions:
                if position.stop_loss or position.take_profit:
                    result = await session.execute(
                        select(OHLCVData).where(
                            and_(
                                OHLCVData.instrument_id == position.instrument_id,
                                OHLCVData.timeframe == Timeframe.MINUTE_1,
                            )
                        ).order_by(OHLCVData.timestamp.desc()).limit(1)
                    )
                    latest = result.scalar_one_or_none()
                    if not latest:
                        continue

                    should_close = False
                    close_reason = ""

                    if position.side == "long":
                        if position.stop_loss and latest.low <= position.stop_loss:
                            should_close = True
                            close_reason = "stop_loss"
                        elif position.take_profit and latest.high >= position.take_profit:
                            should_close = True
                            close_reason = "take_profit"
                    else:
                        if position.stop_loss and latest.high >= position.stop_loss:
                            should_close = True
                            close_reason = "stop_loss"
                        elif position.take_profit and latest.low <= position.take_profit:
                            should_close = True
                            close_reason = "take_profit"

                    if should_close:
                        # Create closing order
                        close_order = Order(
                            account_id=position.account_id,
                            instrument_id=position.instrument_id,
                            symbol=position.symbol,
                            side="sell" if position.side == "long" else "buy",
                            order_type="market",
                            status="pending",
                            quantity=position.quantity,
                            strategy_id=position.strategy_id,
                            agent_id=position.agent_id,
                        )
                        session.add(close_order)
                        await session.flush()
                        await self._simulate_fill(close_order, session)
                        position.closed_at = datetime.now(timezone.utc)


class AuditorAgent(BaseAgent):
    """AGENT 09 - Auditor: Records every system event."""

    agent_id = "AGENT_09"
    name = "Auditor"
    description = "Records every signal, decision, order, and system event for compliance and analysis"
    agent_type = "auditor"
    role = "Audit logging and compliance"
    priority = 8
    capabilities = [
        AgentCapability.AUDITING,
    ]
    default_config = {
        "enabled": True,
        "log_level": "INFO",
        "retention_days": 90,
        "log_all_signals": True,
        "log_all_orders": True,
        "log_all_trades": True,
        "log_risk_events": True,
    }
    run_interval_seconds = 10

    async def _execute_cycle(self):
        """Audit cycle - in practice, this would be event-driven."""
        # This agent primarily works through event handlers
        # The cycle can be used for periodic audit tasks
        await self._cleanup_old_logs()
        await self._verify_audit_integrity()

    async def _cleanup_old_logs(self):
        """Clean up old audit logs based on retention policy."""
        pass

    async def _verify_audit_integrity(self):
        """Verify audit log integrity."""
        pass

    async def log_event(self, event_type: AuditEventType, actor_type: str, actor_id: str,
                        action: str, description: str = None, **kwargs):
        """Log an audit event."""
        async with get_db_session() as session:
            audit = AuditLog(
                event_type=event_type.value,
                event_id=str(uuid.uuid4()),
                correlation_id=kwargs.get("correlation_id"),
                actor_type=actor_type,
                actor_id=actor_id,
                actor_name=kwargs.get("actor_name"),
                account_id=kwargs.get("account_id"),
                strategy_id=kwargs.get("strategy_id"),
                agent_id=kwargs.get("agent_id"),
                instrument_id=kwargs.get("instrument_id"),
                symbol=kwargs.get("symbol"),
                action=action,
                description=description,
                before_state=kwargs.get("before_state"),
                after_state=kwargs.get("after_state"),
                metadata=kwargs.get("metadata"),
                success=kwargs.get("success", True),
                error_message=kwargs.get("error_message"),
                error_code=kwargs.get("error_code"),
                ip_address=kwargs.get("ip_address"),
                user_agent=kwargs.get("user_agent"),
                session_id=kwargs.get("session_id"),
            )
            session.add(audit)

    async def _handle_message(self, message: AgentMessage):
        """Handle audit events from other agents."""
        if message.message_type == "audit_event":
            await self.log_event(
                event_type=AuditEventType(message.payload.get("event_type")),
                actor_type=message.payload.get("actor_type"),
                actor_id=message.payload.get("actor_id"),
                action=message.payload.get("action"),
                description=message.payload.get("description"),
                **message.payload.get("kwargs", {})
            )


class PerformanceAnalystAgent(BaseAgent):
    """AGENT 10 - Performance Analyst: Evaluates strategies and agents."""

    agent_id = "AGENT_10"
    name = "Performance Analyst"
    description = "Evaluates strategy and agent performance, produces reports"
    agent_type = "performance_analyst"
    role = "Performance evaluation and reporting"
    priority = 9
    capabilities = [
        AgentCapability.PERFORMANCE_ANALYSIS,
    ]
    default_config = {
        "enabled": True,
        "report_interval": 3600,
        "metrics": ["sharpe", "sortino", "calmar", "profit_factor", "win_rate", "expectancy"],
        "lookback_days": 30,
    }
    run_interval_seconds = 3600

    async def _execute_cycle(self):
        """Generate performance reports."""
        await self._analyze_strategy_performance()
        await self._analyze_agent_performance()
        await self._analyze_portfolio_performance()
        await self._generate_performance_report()

    async def _analyze_strategy_performance(self):
        """Analyze performance of all strategies."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Strategy).where(Strategy.status == "active")
            )
            strategies = result.scalars().all()

            for strategy in strategies:
                perf = await self._calculate_strategy_performance(strategy, session)
                if perf:
                    # Update strategy metrics
                    strategy.total_return = perf.get("total_return")
                    strategy.sharpe_ratio = perf.get("sharpe_ratio")
                    strategy.max_drawdown = perf.get("max_drawdown")
                    strategy.win_rate = perf.get("win_rate")
                    strategy.profit_factor = perf.get("profit_factor")
                    strategy.expectancy = perf.get("expectancy")
                    strategy.total_trades = perf.get("total_trades", 0)

    async def _calculate_strategy_performance(self, strategy: Strategy, session: AsyncSession) -> Optional[Dict]:
        """Calculate performance metrics for a strategy."""
        # Get trades for this strategy
        result = await session.execute(
            select(Trade).where(Trade.strategy_id == strategy.id)
        )
        trades = result.scalars().all()

        if not trades:
            return None

        # Calculate metrics
        pnls = [float(t.pnl) for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]

        total_trades = len(trades)
        winning_trades = len(wins)
        losing_trades = len(losses)
        win_rate = winning_trades / total_trades if total_trades > 0 else 0

        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

        avg_win = gross_profit / winning_trades if winning_trades > 0 else 0
        avg_loss = gross_loss / losing_trades if losing_trades > 0 else 0
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss) if total_trades > 0 else 0

        total_pnl = sum(pnls)

        # Sharpe ratio (simplified)
        returns = pnls
        if len(returns) > 1:
            import numpy as np
            mean_return = np.mean(returns)
            std_return = np.std(returns)
            sharpe = mean_return / std_return * np.sqrt(252) if std_return > 0 else 0
        else:
            sharpe = 0

        # Max drawdown
        equity_curve = []
        equity = 0
        for pnl in pnls:
            equity += pnl
            equity_curve.append(equity)

        peak = equity_curve[0]
        max_dd = 0
        for eq in equity_curve:
            if eq > peak:
                peak = eq
            dd = (peak - eq) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)

        return {
            "total_return": total_pnl,
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "expectancy": expectancy,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "sharpe_ratio": sharpe,
            "max_drawdown": max_dd,
        }

    async def _analyze_agent_performance(self):
        """Analyze performance of all agents."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Agent).where(Agent.is_system_agent == True)
            )
            agents = result.scalars().all()

            for agent in agents:
                perf = await self._calculate_agent_performance(agent, session)
                if perf:
                    agent.total_signals_generated = perf.get("signals_generated", 0)
                    agent.signals_accepted = perf.get("signals_accepted", 0)
                    agent.signals_rejected = perf.get("signals_rejected", 0)
                    agent.total_pnl = Decimal(str(perf.get("total_pnl", 0)))
                    agent.win_rate = perf.get("win_rate")
                    agent.avg_profit_per_trade = perf.get("avg_profit_per_trade")

    async def _calculate_agent_performance(self, agent: Agent, session: AsyncSession) -> Optional[Dict]:
        """Calculate performance for an agent."""
        result = await session.execute(
            select(Signal).where(Signal.agent_id == agent.id)
        )
        signals = result.scalars().all()

        if not signals:
            return None

        total = len(signals)
        executed = sum(1 for s in signals if s.is_executed)
        rejected = sum(1 for s in signals if s.risk_check_passed == False)

        # Get P&L from executed signals
        signal_ids = [s.id for s in signals if s.is_executed]
        if signal_ids:
            result = await session.execute(
                select(Trade).where(Trade.signal_id.in_(signal_ids))
            )
            trades = result.scalars().all()
            total_pnl = sum(float(t.pnl) for t in trades)
            pnls = [float(t.pnl) for t in trades]
            wins = [p for p in pnls if p > 0]
            win_rate = len(wins) / len(pnls) if pnls else 0
            avg_profit = sum(pnls) / len(pnls) if pnls else 0
        else:
            total_pnl = 0
            win_rate = 0
            avg_profit = 0

        return {
            "signals_generated": total,
            "signals_accepted": executed,
            "signals_rejected": rejected,
            "total_pnl": total_pnl,
            "win_rate": win_rate,
            "avg_profit_per_trade": avg_profit,
        }

    async def _analyze_portfolio_performance(self):
        """Analyze portfolio performance."""
        pass

    async def _generate_performance_report(self):
        """Generate comprehensive performance report."""
        report = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "strategies": [],
            "agents": [],
            "portfolio": {},
        }

        async with get_db_session() as session:
            # Strategy performance
            result = await session.execute(
                select(Strategy).where(Strategy.status.in_(["active", "validated"]))
            )
            for strategy in result.scalars().all():
                report["strategies"].append({
                    "id": strategy.id,
                    "name": strategy.name,
                    "type": strategy.strategy_type.value,
                    "status": strategy.status.value,
                    "total_return": float(strategy.total_return) if strategy.total_return else 0,
                    "sharpe": strategy.sharpe_ratio,
                    "max_dd": strategy.max_drawdown,
                    "win_rate": strategy.win_rate,
                    "profit_factor": strategy.profit_factor,
                    "trades": strategy.total_trades,
                })

            # Agent performance
            result = await session.execute(
                select(Agent).where(Agent.is_system_agent == True)
            )
            for agent in result.scalars().all():
                report["agents"].append({
                    "id": agent.agent_id,
                    "name": agent.name,
                    "type": agent.agent_type,
                    "status": agent.status.value,
                    "signals": agent.total_signals_generated,
                    "accepted": agent.signals_accepted,
                    "rejected": agent.signals_rejected,
                    "pnl": float(agent.total_pnl),
                    "win_rate": agent.win_rate,
                })

        await self.broadcast("performance_report", report)


# Register all agents with the manager
def register_all_agents(manager: AgentManager, db_agents: Dict[str, Agent] = None):
    """Register all agents with the manager (10 core + 1 live execution)."""
    agents = [
        MasterSupervisorAgent,
        TrendAnalystAgent,
        MomentumAnalystAgent,
        MeanReversionStrategistAgent,
        BreakoutStrategistAgent,
        VolatilityVolumeAnalystAgent,
        RiskManagerAgent,
        TradeExecutionSimulatorAgent,
        AuditorAgent,
        PerformanceAnalystAgent,
        LiveExecutionAgent,  # AGENT_08_LIVE - Binance live execution
    ]

    for agent_class in agents:
        db_agent = db_agents.get(agent_class.agent_id) if db_agents else None
        agent = agent_class(db_agent=db_agent)
        manager.register_agent(agent)

    return manager