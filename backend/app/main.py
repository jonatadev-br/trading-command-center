"""Main FastAPI application for Trading Command Center."""

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import init_db, close_db
from app.api.routes import router as api_router
from app.agents.base import agent_manager
from app.agents.specialized import register_all_agents
from app.services.risk_engine import risk_engine
from app.services.paper_trading import paper_trading_engine

settings = get_settings()


# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Trading Command Center...")

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Initialize agents
    await register_agents()
    logger.info("Agents registered")

    # Start risk engine
    await risk_engine.start()
    logger.info("Risk engine started")

    # Start paper trading engine
    await paper_trading_engine.start()
    logger.info("Paper trading engine started")

    # Start all agents
    await agent_manager.start_all()
    logger.info("All agents started")

    logger.info("Trading Command Center started successfully")

    yield

    # Shutdown
    logger.info("Shutting down Trading Command Center...")

    await agent_manager.stop_all()
    logger.info("Agents stopped")

    await paper_trading_engine.stop()
    logger.info("Paper trading engine stopped")

    await risk_engine.stop()
    logger.info("Risk engine stopped")

    await close_db()
    logger.info("Database closed")

    logger.info("Trading Command Center shutdown complete")


async def register_agents():
    """Register all agents with the manager."""
    from app.models import Agent
    from app.core.database import get_db_session

    # Get or create agent records in database
    async with get_db_session() as session:
        # Define core agents
        core_agents = [
            {
                "agent_id": "AGENT_01",
                "name": "Master Supervisor",
                "description": "Coordinates all agents, manages execution priorities, monitors system health",
                "agent_type": "master_supervisor",
                "role": "System coordination and oversight",
                "priority": 1,
                "is_system_agent": True,
                "run_interval_seconds": 60,
            },
            {
                "agent_id": "AGENT_02",
                "name": "Trend Analyst",
                "description": "Analyzes market trends across multiple timeframes using trend indicators",
                "agent_type": "trend_analyst",
                "role": "Trend analysis and direction detection",
                "priority": 2,
                "is_system_agent": True,
                "run_interval_seconds": 300,
            },
            {
                "agent_id": "AGENT_03",
                "name": "Momentum Analyst",
                "description": "Analyzes momentum using RSI, MACD, Stochastic and other momentum indicators",
                "agent_type": "momentum_analyst",
                "role": "Momentum analysis and overbought/oversold detection",
                "priority": 3,
                "is_system_agent": True,
                "run_interval_seconds": 300,
            },
            {
                "agent_id": "AGENT_04",
                "name": "Mean Reversion Strategist",
                "description": "Identifies mean reversion opportunities using Bollinger Bands, RSI extremes, and statistical measures",
                "agent_type": "mean_reversion_strategist",
                "role": "Mean reversion strategy and signal generation",
                "priority": 4,
                "is_system_agent": True,
                "run_interval_seconds": 300,
            },
            {
                "agent_id": "AGENT_05",
                "name": "Breakout Strategist",
                "description": "Identifies breakout opportunities using price channels, volume, and volatility",
                "agent_type": "breakout_strategist",
                "role": "Breakout detection and signal generation",
                "priority": 5,
                "is_system_agent": True,
                "run_interval_seconds": 300,
            },
            {
                "agent_id": "AGENT_06",
                "name": "Volatility & Volume Analyst",
                "description": "Analyzes volatility regimes, volume changes, and abnormal market conditions",
                "agent_type": "volatility_volume_analyst",
                "role": "Volatility and volume regime analysis",
                "priority": 6,
                "is_system_agent": True,
                "run_interval_seconds": 300,
            },
            {
                "agent_id": "AGENT_07",
                "name": "Risk Manager",
                "description": "Enforces risk limits, validates signals, manages portfolio exposure",
                "agent_type": "risk_manager",
                "role": "Risk management and signal validation",
                "priority": 1,
                "is_system_agent": True,
                "run_interval_seconds": 60,
            },
            {
                "agent_id": "AGENT_08",
                "name": "Trade Execution Simulator",
                "description": "Receives approved signals and executes simulated orders with realistic fill assumptions",
                "agent_type": "trade_execution_simulator",
                "role": "Simulated order execution and position management",
                "priority": 7,
                "is_system_agent": True,
                "run_interval_seconds": 10,
            },
            {
                "agent_id": "AGENT_09",
                "name": "Auditor",
                "description": "Records every signal, decision, order, and system event for compliance and analysis",
                "agent_type": "auditor",
                "role": "Audit logging and compliance",
                "priority": 8,
                "is_system_agent": True,
                "run_interval_seconds": 10,
            },
            {
                "agent_id": "AGENT_10",
                "name": "Performance Analyst",
                "description": "Evaluates strategy and agent performance, produces reports",
                "agent_type": "performance_analyst",
                "role": "Performance evaluation and reporting",
                "priority": 9,
                "is_system_agent": True,
                "run_interval_seconds": 3600,
            },
            {
                "agent_id": "AGENT_08_LIVE",
                "name": "Live Trade Execution (Binance)",
                "description": "Receives approved signals and executes REAL orders on Binance Spot",
                "agent_type": "live_execution",
                "role": "Live order execution and position management",
                "priority": 7,
                "is_system_agent": False,  # Not enabled by default - requires API keys
                "run_interval_seconds": 5,
            },
        ]

        db_agents = {}
        for agent_data in core_agents:
            result = await session.execute(
                select(Agent).where(Agent.agent_id == agent_data["agent_id"])
            )
            db_agent = result.scalar_one_or_none()

            if not db_agent:
                db_agent = Agent(**agent_data)
                session.add(db_agent)
                await session.flush()

            db_agents[agent_data["agent_id"]] = db_agent

        await session.commit()

    # Register with manager
    register_all_agents(agent_manager, db_agents)


# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Multi-agent AI trading command center",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router, prefix=settings.api_prefix)


# Health check
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": settings.app_version,
    }


# Root endpoint
@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Multi-agent AI trading command center",
        "docs_url": "/docs",
        "health_url": "/health",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.exception("Unhandled exception")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )