"""Pytest configuration for Trading Command Center tests."""

import pytest
import asyncio
from typing import AsyncGenerator


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_db_session():
    """Mock database session for testing."""
    from unittest.mock import AsyncMock, MagicMock
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.close = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.refresh = AsyncMock()
    session.get = AsyncMock()
    return session


@pytest.fixture
def sample_instrument():
    """Create a sample instrument for testing."""
    from app.models import Instrument, AssetClass, Exchange
    from decimal import Decimal
    
    instrument = Instrument(
        id=1,
        symbol="EURUSD",
        name="Euro / US Dollar",
        asset_class=AssetClass.FOREX,
        exchange=Exchange.INTERBANK,
        currency="EUR",
        quote_currency="USD",
        price_precision=5,
        contract_size=Decimal("100000"),
        tick_size=Decimal("0.00001"),
    )
    return instrument


@pytest.fixture
def sample_account():
    """Create a sample virtual account for testing."""
    from app.models import VirtualAccount, AccountType, AccountStatus
    from decimal import Decimal
    
    account = VirtualAccount(
        id=1,
        name="Test Account",
        account_type=AccountType.PAPER,
        status=AccountStatus.ACTIVE,
        initial_balance=Decimal("100000"),
        base_currency="USD",
        current_balance=Decimal("100000"),
        equity=Decimal("100000"),
        free_margin=Decimal("100000"),
        used_margin=Decimal("0"),
        peak_equity=Decimal("100000"),
    )
    return account


@pytest.fixture
def sample_position(sample_account, sample_instrument):
    """Create a sample position for testing."""
    from app.models import Position, PositionSide
    from decimal import Decimal
    
    position = Position(
        id=1,
        account_id=sample_account.id,
        instrument_id=sample_instrument.id,
        symbol="EURUSD",
        side=PositionSide.LONG,
        quantity=Decimal("1.0"),
        entry_price=Decimal("1.0850"),
        current_price=Decimal("1.0875"),
        stop_loss=Decimal("1.0800"),
        take_profit=Decimal("1.0950"),
    )
    return position


@pytest.fixture
def sample_strategy():
    """Create a sample strategy for testing."""
    from app.models import Strategy, StrategyType, StrategyStatus
    
    strategy = Strategy(
        id=1,
        name="test_strategy",
        display_name="Test Strategy",
        strategy_type=StrategyType.TREND_FOLLOWING,
        status=StrategyStatus.ACTIVE,
    )
    return strategy


# Pytest markers
pytest.mark.asyncio = pytest.mark.asyncio
pytest.mark.slow = pytest.mark.skip(reason="Slow test")
pytest.mark.integration = pytest.mark.skip(reason="Integration test")