"""Base agent framework for the multi-agent trading system."""

import asyncio
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set
from enum import Enum

from pydantic import BaseModel, Field
from sqlalchemy import select, and_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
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
)
from app.services.indicators import calculate_indicators, get_latest_indicators
from app.services.strategies import StrategyEngine, StrategyContext, SignalResult, strategy_engine


class AgentMessage(BaseModel):
    """Message for inter-agent communication."""
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    sender_id: str
    recipient_id: Optional[str] = None  # None = broadcast
    message_type: str
    payload: Dict[str, Any]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: Optional[str] = None


class AgentCapability(str, Enum):
    """Agent capabilities."""
    MARKET_ANALYSIS = "market_analysis"
    SIGNAL_GENERATION = "signal_generation"
    RISK_ASSESSMENT = "risk_assessment"
    ORDER_EXECUTION = "order_execution"
    PORTFOLIO_MANAGEMENT = "portfolio_management"
    PERFORMANCE_ANALYSIS = "performance_analysis"
    SUPERVISION = "supervision"
    AUDITING = "auditing"


class BaseAgent(ABC):
    """Base class for all trading agents."""

    # Agent identification
    agent_id: str = "BASE_AGENT"
    name: str = "Base Agent"
    description: str = "Base agent class"
    agent_type: str = "base"
    role: str = "Base role"
    priority: int = 5
    capabilities: List[AgentCapability] = []

    # Configuration
    default_config: Dict[str, Any] = {}
    run_interval_seconds: int = 300
    watched_symbols: List[str] = []
    watched_timeframes: List[Timeframe] = []

    def __init__(self, config: Optional[Dict[str, Any]] = None, db_agent: Optional[Agent] = None):
        self.config = {**self.default_config, **(config or {})}
        self.db_agent = db_agent
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._message_queue: asyncio.Queue = asyncio.Queue()
        self._subscriptions: Set[str] = set()

    @property
    def is_running(self) -> bool:
        return self._running

    async def start(self):
        """Start the agent."""
        if self._running:
            return

        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        await self._on_start()

    async def stop(self):
        """Stop the agent."""
        if not self._running:
            return

        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._on_stop()

    async def pause(self):
        """Pause the agent."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._on_pause()

    async def resume(self):
        """Resume the agent."""
        if self._running:
            return
        await self.start()

    async def _run_loop(self):
        """Main agent loop."""
        try:
            while self._running:
                start_time = datetime.now(timezone.utc)

                try:
                    await self._process_messages()
                    await self._execute_cycle()
                except Exception as e:
                    await self._log_error(f"Error in agent cycle: {e}")
                    await self._handle_error(e)

                # Calculate sleep time
                elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
                sleep_time = max(0, self.run_interval_seconds - elapsed)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            await self._log_error(f"Fatal error in agent loop: {e}")
            await self._handle_error(e)
            raise

    @abstractmethod
    async def _execute_cycle(self):
        """Execute one cycle of agent work."""
        pass

    async def _process_messages(self):
        """Process incoming messages."""
        while not self._message_queue.empty():
            try:
                message = self._message_queue.get_nowait()
                await self._handle_message(message)
            except asyncio.QueueEmpty:
                break
            except Exception as e:
                await self._log_error(f"Error processing message: {e}")

    async def _handle_message(self, message: AgentMessage):
        """Handle incoming message."""
        pass

    async def send_message(self, message: AgentMessage):
        """Send message to message bus (implemented by agent manager)."""
        pass

    async def broadcast(self, message_type: str, payload: Dict[str, Any]):
        """Broadcast message to all agents."""
        message = AgentMessage(
            sender_id=self.agent_id,
            recipient_id=None,
            message_type=message_type,
            payload=payload,
        )
        await self.send_message(message)

    async def _on_start(self):
        """Called when agent starts."""
        await self._log_info(f"Agent {self.name} started")
        await self._update_db_status(AgentStatus.RUNNING)

    async def _on_stop(self):
        """Called when agent stops."""
        await self._log_info(f"Agent {self.name} stopped")
        await self._update_db_status(AgentStatus.STOPPED)

    async def _on_pause(self):
        """Called when agent pauses."""
        await self._log_info(f"Agent {self.name} paused")
        await self._update_db_status(AgentStatus.PAUSED)

    async def _handle_error(self, error: Exception):
        """Handle error."""
        await self._log_error(str(error))
        await self._update_db_status(AgentStatus.ERROR)

    async def _update_db_status(self, status: AgentStatus):
        """Update agent status in database."""
        if not self.db_agent:
            return

        async with get_db_session() as session:
            await session.execute(
                update(Agent)
                .where(Agent.id == self.db_agent.id)
                .values(status=status, last_error=str(error) if status == AgentStatus.ERROR else None)
            )

    async def _log_info(self, message: str, context: Optional[Dict] = None):
        """Log info message."""
        await self._log("INFO", message, context)

    async def _log_warning(self, message: str, context: Optional[Dict] = None):
        """Log warning message."""
        await self._log("WARNING", message, context)

    async def _log_error(self, message: str, context: Optional[Dict] = None):
        """Log error message."""
        await self._log("ERROR", message, context)

    async def _log(self, level: str, message: str, context: Optional[Dict] = None):
        """Log message to database."""
        if not self.db_agent:
            return

        async with get_db_session() as session:
            log = AgentLog(
                agent_id=self.db_agent.id,
                level=level,
                message=message,
                context=context or {},
            )
            session.add(log)

    async def get_market_data(
        self,
        symbol: str,
        timeframe: Timeframe,
        lookback: int = 500,
    ) -> List[OHLCVData]:
        """Get market data for analysis."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Instrument).where(Instrument.symbol == symbol.upper())
            )
            instrument = result.scalar_one_or_none()
            if not instrument:
                return []

            result = await session.execute(
                select(OHLCVData).where(
                    and_(
                        OHLCVData.instrument_id == instrument.id,
                        OHLCVData.timeframe == timeframe,
                    )
                ).order_by(OHLCVData.timestamp.desc()).limit(lookback)
            )
            return list(reversed(result.scalars().all()))

    async def calculate_indicators(
        self,
        records: List[OHLCVData],
        config: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Calculate technical indicators."""
        return calculate_indicators(records, config)

    async def get_latest_indicators(
        self,
        records: List[OHLCVData],
        config: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Get latest indicator values."""
        return get_latest_indicators(records, config)

    async def create_signal(
        self,
        signal_result: SignalResult,
        strategy_id: Optional[int] = None,
        instrument_id: Optional[int] = None,
    ) -> Signal:
        """Create and save a signal."""
        async with get_db_session() as session:
            signal = Signal(
                strategy_id=strategy_id,
                agent_id=self.db_agent.id if self.db_agent else None,
                instrument_id=instrument_id,
                symbol=signal_result.market_context.get("symbol", ""),
                signal_type=signal_result.signal_type.value,
                strength=signal_result.strength.value,
                price=signal_result.price,
                stop_loss=signal_result.stop_loss,
                take_profit=signal_result.take_profit,
                suggested_quantity=signal_result.suggested_quantity,
                suggested_risk_pct=signal_result.suggested_risk_pct,
                reasoning=signal_result.reasoning,
                indicator_values=signal_result.indicator_values,
                market_context=signal_result.market_context,
                expires_at=signal_result.expires_at,
            )
            session.add(signal)
            await session.flush()
            return signal


class AgentManager:
    """Manages the lifecycle of all agents."""

    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self._message_bus: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._dispatch_task: Optional[asyncio.Task] = None

    def register_agent(self, agent: BaseAgent):
        """Register an agent."""
        self.agents[agent.agent_id] = agent

    def unregister_agent(self, agent_id: str):
        """Unregister an agent."""
        self.agents.pop(agent_id, None)

    def get_agent(self, agent_id: str) -> Optional[BaseAgent]:
        """Get agent by ID."""
        return self.agents.get(agent_id)

    def get_all_agents(self) -> List[BaseAgent]:
        """Get all agents."""
        return list(self.agents.values())

    async def start_all(self):
        """Start all registered agents."""
        self._running = True
        self._dispatch_task = asyncio.create_task(self._dispatch_messages())

        for agent in self.agents.values():
            if agent.config.get("enabled", True):
                await agent.start()

    async def stop_all(self):
        """Stop all agents."""
        self._running = False
        if self._dispatch_task:
            self._dispatch_task.cancel()
            try:
                await self._dispatch_task
            except asyncio.CancelledError:
                pass

        for agent in self.agents.values():
            await agent.stop()

    async def pause_agent(self, agent_id: str):
        """Pause a specific agent."""
        agent = self.agents.get(agent_id)
        if agent:
            await agent.pause()

    async def resume_agent(self, agent_id: str):
        """Resume a specific agent."""
        agent = self.agents.get(agent_id)
        if agent:
            await agent.resume()

    async def _dispatch_messages(self):
        """Dispatch messages between agents."""
        try:
            while self._running:
                try:
                    message = await asyncio.wait_for(self._message_bus.get(), timeout=1.0)
                    await self._deliver_message(message)
                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    print(f"Error dispatching message: {e}")
        except asyncio.CancelledError:
            pass

    async def _deliver_message(self, message: AgentMessage):
        """Deliver message to recipient(s)."""
        if message.recipient_id:
            # Direct message
            agent = self.agents.get(message.recipient_id)
            if agent:
                await agent._message_queue.put(message)
        else:
            # Broadcast to all except sender
            for agent_id, agent in self.agents.items():
                if agent_id != message.sender_id:
                    await agent._message_queue.put(message)

    async def send_message(self, message: AgentMessage):
        """Send message to bus for delivery."""
        await self._message_bus.put(message)

    async def broadcast(self, sender_id: str, message_type: str, payload: Dict[str, Any]):
        """Broadcast message from sender."""
        message = AgentMessage(
            sender_id=sender_id,
            recipient_id=None,
            message_type=message_type,
            payload=payload,
        )
        await self._message_bus.put(message)

    def get_agent_statuses(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all agents."""
        return {
            agent_id: {
                "agent_id": agent.agent_id,
                "name": agent.name,
                "type": agent.agent_type,
                "status": "running" if agent.is_running else "stopped",
                "priority": agent.priority,
                "capabilities": [c.value for c in agent.capabilities],
            }
            for agent_id, agent in self.agents.items()
        }


# Global agent manager
agent_manager = AgentManager()