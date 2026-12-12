"""Tests for agents and multi-agent system."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from decimal import Decimal
from datetime import datetime, timezone

from app.agents.specialized import (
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
)


@pytest.fixture
def mock_agent_config():
    return {"enabled": True}


class TestMasterSupervisorAgent:
    """Tests for Master Supervisor Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = MasterSupervisorAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_01"
        assert agent.name == "Master Supervisor"
        assert agent.priority == 1
        assert agent.agent_type == "master_supervisor"
    
    @pytest.mark.asyncio
    async def test_agent_start_stop(self, mock_agent_config):
        agent = MasterSupervisorAgent(config=mock_agent_config)
        await agent.start()
        assert agent.is_running is True
        await agent.stop()
        assert agent.is_running is False


class TestTrendAnalystAgent:
    """Tests for Trend Analyst Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = TrendAnalystAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_02"
        assert agent.name == "Trend Analyst"
        assert agent.priority == 2
        assert agent.agent_type == "trend_analyst"
    
    @pytest.mark.asyncio
    async def test_classify_trend(self, mock_agent_config):
        agent = TrendAnalystAgent(config=mock_agent_config)
        
        # Test bullish trend
        trend = agent._classify_trend(
            price=110, sma_20=105, sma_50=100, sma_200=90,
            ema_20=106, ema_50=101
        )
        assert trend["direction"] == "bullish"
        assert trend["strength"] > 0
        
        # Test bearish trend
        trend = agent._classify_trend(
            price=90, sma_20=95, sma_50=100, sma_200=110,
            ema_20=94, ema_50=99
        )
        assert trend["direction"] == "bearish"
        assert trend["strength"] > 0
        
        # Test neutral trend
        trend = agent._classify_trend(
            price=100, sma_20=100, sma_50=100, sma_200=100,
            ema_20=100, ema_50=100
        )
        assert trend["direction"] == "neutral"
        assert trend["strength"] == 0.0


class TestMomentumAnalystAgent:
    """Tests for Momentum Analyst Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = MomentumAnalystAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_03"
        assert agent.name == "Momentum Analyst"
        assert agent.priority == 3


class TestMeanReversionStrategistAgent:
    """Tests for Mean Reversion Strategist Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = MeanReversionStrategistAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_04"
        assert agent.name == "Mean Reversion Strategist"
        assert agent.priority == 4


class TestBreakoutStrategistAgent:
    """Tests for Breakout Strategist Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = BreakoutStrategistAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_05"
        assert agent.name == "Breakout Strategist"
        assert agent.priority == 5


class TestVolatilityVolumeAnalystAgent:
    """Tests for Volatility & Volume Analyst Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = VolatilityVolumeAnalystAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_06"
        assert agent.name == "Volatility & Volume Analyst"
        assert agent.priority == 6


class TestRiskManagerAgent:
    """Tests for Risk Manager Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = RiskManagerAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_07"
        assert agent.name == "Risk Manager"
        assert agent.priority == 1  # Highest priority
    
    @pytest.mark.asyncio
    async def test_check_signal_risk_daily_loss(self, mock_agent_config):
        agent = RiskManagerAgent(config=mock_agent_config)
        # Would need mock database session to test fully
        pass


class TestTradeExecutionSimulatorAgent:
    """Tests for Trade Execution Simulator Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = TradeExecutionSimulatorAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_08"
        assert agent.name == "Trade Execution Simulator"
        assert agent.priority == 7


class TestAuditorAgent:
    """Tests for Auditor Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = AuditorAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_09"
        assert agent.name == "Auditor"
        assert agent.priority == 8


class TestPerformanceAnalystAgent:
    """Tests for Performance Analyst Agent."""
    
    @pytest.mark.asyncio
    async def test_agent_initialization(self, mock_agent_config):
        agent = PerformanceAnalystAgent(config=mock_agent_config)
        assert agent.agent_id == "AGENT_10"
        assert agent.name == "Performance Analyst"
        assert agent.priority == 9


class TestAgentRegistration:
    """Test agent registration with manager."""
    
    @pytest.mark.asyncio
    async def test_register_all_agents(self):
        from app.agents.base import AgentManager
        from app.agents.specialized import register_all_agents
        
        manager = AgentManager()
        register_all_agents(manager)
        
        assert len(manager.agents) == 10
        
        # Check all 10 agents are registered
        expected_ids = [f"AGENT_{i:02d}" for i in range(1, 11)]
        for agent_id in expected_ids:
            assert agent_id in manager.agents
            agent = manager.get_agent(agent_id)
            assert agent is not None
            assert agent.agent_id == agent_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])