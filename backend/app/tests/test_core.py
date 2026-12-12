"""Core tests for Trading Command Center."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone

# Test configuration and settings
def test_settings_loading():
    """Test that settings can be loaded."""
    from app.core.config import get_settings
    settings = get_settings()
    assert settings.app_name == "Trading Command Center"
    assert settings.api_prefix == "/api/v1"
    assert settings.secret_key is not None
    assert len(settings.secret_key) >= 32


def test_database_models_import():
    """Test that all database models can be imported."""
    from app.models import (
        Instrument,
        OHLCVData,
        DataSource,
        VirtualAccount,
        Order,
        Position,
        Trade,
        Strategy,
        Signal,
        Agent,
        RiskRule,
        RiskCheck,
        RiskViolation,
        KillSwitch,
        AuditLog,
        Backtest,
        BacktestTrade,
    )
    assert Instrument is not None
    assert OHLCVData is not None
    assert VirtualAccount is not None


def test_enums():
    """Test that all enums are properly defined."""
    from app.models import (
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
        AccountType,
        AccountStatus,
        RiskRuleType,
        RiskViolationAction,
        AuditEventType,
        BacktestStatus,
        BacktestMode,
    )
    # Test a few enum values
    assert AssetClass.FOREX.value == "forex"
    assert Exchange.BINANCE.value == "binance"
    assert Timeframe.HOUR_1.value == "1h"
    assert OrderSide.BUY.value == "buy"
    assert OrderType.MARKET.value == "market"
    assert OrderStatus.PENDING.value == "pending"
    assert PositionSide.LONG.value == "long"
    assert SignalType.ENTRY_LONG.value == "entry_long"
    assert SignalStrength.STRONG.value == "strong"
    assert StrategyStatus.ACTIVE.value == "active"
    assert StrategyType.TREND_FOLLOWING.value == "trend_following"
    assert AgentStatus.RUNNING.value == "running"
    assert AccountType.PAPER.value == "paper"
    assert AccountStatus.ACTIVE.value == "active"
    assert RiskRuleType.MAX_DAILY_LOSS.value == "max_daily_loss"
    assert RiskViolationAction.REJECT_ORDER.value == "reject_order"
    assert AuditEventType.SIGNAL_GENERATED.value == "signal_generated"
    assert BacktestStatus.COMPLETED.value == "completed"
    assert BacktestMode.WALK_FORWARD.value == "walk_forward"


def test_strategy_registry():
    """Test that strategy registry works."""
    from app.services.strategies import list_strategies, get_strategy_class
    
    strategies = list_strategies()
    assert len(strategies) >= 4
    strategy_names = [s["name"] for s in strategies]
    assert "trend_following" in strategy_names
    assert "mean_reversion" in strategy_names
    assert "breakout" in strategy_names
    assert "momentum" in strategy_names
    
    # Test getting strategy class
    trend_class = get_strategy_class("trend_following")
    assert trend_class is not None
    assert trend_class.name == "trend_following"


def test_indicators_service():
    """Test indicators service basic functionality."""
    from app.services.indicators import IndicatorsService
    import pandas as pd
    
    # Create sample data
    dates = pd.date_range(start="2024-01-01", periods=50, freq="1h")
    data = pd.DataFrame({
        "open": [100 + i * 0.1 for i in range(50)],
        "high": [101 + i * 0.1 for i in range(50)],
        "low": [99 + i * 0.1 for i in range(50)],
        "close": [100.5 + i * 0.1 for i in range(50)],
        "volume": [1000] * 50,
    }, index=dates)
    
    # Test SMA
    sma = IndicatorsService.sma(data["close"], 10)
    assert len(sma) == 50
    assert sma.iloc[-1] > 0
    
    # Test RSI
    rsi = IndicatorsService.rsi(data["close"], 14)
    assert len(rsi) == 50
    assert 0 <= rsi.iloc[-1] <= 100
    
    # Test MACD
    macd = IndicatorsService.macd(data["close"])
    assert "MACD_12_26_9" in macd.columns
    assert "MACDs_12_26_9" in macd.columns
    assert "MACDh_12_26_9" in macd.columns


def test_agent_manager():
    """Test agent manager basic functionality."""
    from app.agents.base import AgentManager, BaseAgent, AgentCapability
    from app.agents.specialized import MasterSupervisorAgent
    
    manager = AgentManager()
    
    # Create a test agent
    class TestAgent(BaseAgent):
        agent_id = "TEST_AGENT"
        name = "Test Agent"
        agent_type = "test"
        role = "Testing"
        capabilities = [AgentCapability.MARKET_ANALYSIS]
        
        async def _execute_cycle(self):
            pass
    
    agent = TestAgent()
    manager.register_agent(agent)
    
    assert "TEST_AGENT" in manager.agents
    retrieved = manager.get_agent("TEST_AGENT")
    assert retrieved is agent
    
    statuses = manager.get_agent_statuses()
    assert "TEST_AGENT" in statuses
    assert statuses["TEST_AGENT"]["name"] == "Test Agent"
    assert statuses["TEST_AGENT"]["type"] == "test"


def test_risk_rules():
    """Test risk rule types and enums."""
    from app.models import RiskRuleType, RiskViolationAction
    
    # Test all risk rule types exist
    expected_rules = [
        "max_daily_loss", "max_drawdown", "max_risk_per_trade",
        "max_portfolio_exposure", "max_leverage", "max_consecutive_losses",
        "max_correlated_positions", "max_position_size", "max_daily_trades",
        "trading_hours", "instrument_restriction", "volatility_limit",
        "liquidity_limit", "margin_level", "custom"
    ]
    for rule in expected_rules:
        assert hasattr(RiskRuleType, rule.upper())
    
    # Test violation actions
    expected_actions = [
        "log", "warn", "reject_order", "reduce_position", "close_position",
        "close_all_positions", "halt_strategy", "halt_agent", "halt_account", "kill_switch"
    ]
    for action in expected_actions:
        assert hasattr(RiskViolationAction, action.upper())


def test_decimal_precision():
    """Test decimal precision handling."""
    from decimal import Decimal
    
    # Test that decimal operations work correctly
    price = Decimal("1.08500")
    quantity = Decimal("1.5")
    value = price * quantity
    assert value == Decimal("1.62750")
    
    # Test precision
    price2 = Decimal("1.23456789")
    rounded = round(price2, 5)
    assert rounded == Decimal("1.23457")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])