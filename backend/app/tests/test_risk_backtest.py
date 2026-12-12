"""Tests for risk engine and backtesting."""

import pytest
from decimal import Decimal
from datetime import datetime, timezone, date
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.risk_engine import RiskEngine
from app.services.backtesting import BacktestEngine, BacktestConfig
from app.models import (
    RiskRuleType, RiskViolationAction, RiskCheckResult,
    VirtualAccount, Position, Trade, Instrument,
    RiskRule, RiskCheck, RiskViolation, KillSwitch,
    AccountStatus, PositionSide, Timeframe
)


class TestRiskEngine:
    """Tests for Risk Engine."""
    
    @pytest.fixture
    def risk_engine(self):
        return RiskEngine()
    
    @pytest.fixture
    def mock_account(self):
        account = MagicMock(spec=VirtualAccount)
        account.id = 1
        account.current_balance = Decimal("100000")
        account.peak_equity = Decimal("105000")
        account.current_drawdown = Decimal("5000")
        account.equity = Decimal("100000")
        account.used_margin = Decimal("10000")
        account.status = AccountStatus.ACTIVE
        return account
    
    @pytest.fixture
    def mock_signal(self):
        signal = MagicMock()
        signal.id = 1
        signal.instrument_id = 1
        signal.symbol = "EURUSD"
        signal.price = Decimal("1.0850")
        signal.stop_loss = Decimal("1.0800")
        signal.take_profit = Decimal("1.0950")
        signal.suggested_risk_pct = 0.5
        signal.strategy_id = 1
        signal.agent_id = 1
        return signal
    
    @pytest.mark.asyncio
    async def test_check_daily_loss_within_limit(self, risk_engine, mock_account):
        """Test daily loss check passes when within limit."""
        with patch('app.services.risk_engine.get_db_session') as mock_session:
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar.return_value = Decimal("-500")
            
            passed, details = await risk_engine._check_daily_loss(mock_account, 2.0, {})
            assert passed is True
            assert details["current_value"] == 0.5  # 0.5% loss
    
    @pytest.mark.asyncio
    async def test_check_daily_loss_exceeds_limit(self, risk_engine, mock_account):
        """Test daily loss check fails when exceeding limit."""
        with patch('app.services.risk_engine.get_db_session') as mock_session:
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalar.return_value = Decimal("-3000")
            
            passed, details = await risk_engine._check_daily_loss(mock_account, 2.0, {})
            assert passed is False
            assert details["current_value"] == 3.0  # 3% loss
    
    @pytest.mark.asyncio
    async def test_check_drawdown_within_limit(self, risk_engine, mock_account):
        """Test drawdown check passes when within limit."""
        mock_account.peak_equity = Decimal("100000")
        mock_account.current_drawdown = Decimal("5000")
        
        passed, details = await risk_engine._check_drawdown(mock_account, 10.0, {})
        assert passed is True
        assert details["current_value"] == 5.0  # 5% drawdown
    
    @pytest.mark.asyncio
    async def test_check_drawdown_exceeds_limit(self, risk_engine, mock_account):
        """Test drawdown check fails when exceeding limit."""
        mock_account.peak_equity = Decimal("100000")
        mock_account.current_drawdown = Decimal("15000")
        
        passed, details = await risk_engine._check_drawdown(mock_account, 10.0, {})
        assert passed is False
        assert details["current_value"] == 15.0  # 15% drawdown
    
    @pytest.mark.asyncio
    async def test_check_risk_per_trade(self, risk_engine, mock_signal):
        """Test risk per trade check."""
        # Risk is 0.5%, limit is 1%
        passed, details = await risk_engine._check_risk_per_trade(mock_signal, 1.0, {})
        assert passed is True
        assert details["current_value"] == 0.5
        
        # Risk is 2%, limit is 1%
        mock_signal.suggested_risk_pct = 2.0
        passed, details = await risk_engine._check_risk_per_trade(mock_signal, 1.0, {})
        assert passed is False
        assert details["current_value"] == 2.0
    
    @pytest.mark.asyncio
    async def test_check_portfolio_exposure(self, risk_engine):
        """Test portfolio exposure check."""
        mock_account = MagicMock()
        mock_account.equity = Decimal("100000")
        mock_account.id = 1
        
        with patch('app.services.risk_engine.get_db_session') as mock_session:
            # Mock positions totaling 50% exposure
            mock_pos1 = MagicMock()
            mock_pos1.quantity = Decimal("1")
            mock_pos1.current_price = Decimal("25000")
            mock_pos1.instrument_id = 1
            
            mock_pos2 = MagicMock()
            mock_pos2.quantity = Decimal("1")
            mock_pos2.current_price = Decimal("25000")
            mock_pos2.instrument_id = 2
            
            mock_instrument1 = MagicMock()
            mock_instrument1.asset_class = MagicMock(value="crypto")
            
            mock_instrument2 = MagicMock()
            mock_instrument2.asset_class = MagicMock(value="crypto")
            
            mock_session.return_value.__aenter__.return_value.execute.return_value.scalars.return_value.all.return_value = [mock_pos1, mock_pos2]
            mock_session.return_value.__aenter__.return_value.get.side_effect = [mock_instrument1, mock_instrument2]
            
            passed, details = await risk_engine._check_portfolio_exposure(mock_account, 80.0, {}, mock_session.return_value.__aenter__())
            assert passed is True
            # 50000 / 100000 = 50% exposure
            assert details["current_value"] == 50.0


class TestRiskRules:
    """Tests for risk rule evaluation."""
    
    def test_risk_rule_types(self):
        from app.models import RiskRuleType
        # Ensure all expected rule types exist
        expected = [
            "MAX_DAILY_LOSS", "MAX_DRAWDOWN", "MAX_RISK_PER_TRADE",
            "MAX_PORTFOLIO_EXPOSURE", "MAX_LEVERAGE", "MAX_CONSECUTIVE_LOSSES",
            "MAX_CORRELATED_POSITIONS", "MAX_POSITION_SIZE", "MAX_DAILY_TRADES",
            "TRADING_HOURS", "INSTRUMENT_RESTRICTION", "VOLATILITY_LIMIT",
            "LIQUIDITY_LIMIT", "MARGIN_LEVEL", "CUSTOM"
        ]
        for rule in expected:
            assert hasattr(RiskRuleType, rule)
    
    def test_violation_actions(self):
        from app.models import RiskViolationAction
        expected = [
            "LOG", "WARN", "REJECT_ORDER", "REDUCE_POSITION", "CLOSE_POSITION",
            "CLOSE_ALL_POSITIONS", "HALT_STRATEGY", "HALT_AGENT", "HALT_ACCOUNT", "KILL_SWITCH"
        ]
        for action in expected:
            assert hasattr(RiskViolationAction, action)


class TestBacktestEngine:
    """Tests for Backtest Engine."""
    
    @pytest.fixture
    def backtest_engine(self):
        return BacktestEngine()
    
    @pytest.fixture
    def backtest_config(self):
        return BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 12, 31, tzinfo=timezone.utc),
            timeframe=Timeframe.HOUR_1,
            symbols=["EURUSD", "GBPUSD"],
            initial_balance=Decimal("100000"),
        )
    
    def test_backtest_config_creation(self, backtest_config):
        assert backtest_config.start_date == datetime(2024, 1, 1, tzinfo=timezone.utc)
        assert backtest_config.end_date == datetime(2024, 12, 31, tzinfo=timezone.utc)
        assert backtest_config.timeframe == Timeframe.HOUR_1
        assert backtest_config.symbols == ["EURUSD", "GBPUSD"]
        assert backtest_config.initial_balance == Decimal("100000")
        assert backtest_config.max_position_size_pct == 10.0
    
    def test_walkforward_windows(self, backtest_engine):
        """Test walk-forward window generation."""
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 12, 31, tzinfo=timezone.utc)
        
        windows = backtest_engine._generate_walkforward_windows(
            start, end, 252, 63, 63, True
        )
        
        assert len(windows) > 0
        for train_start, train_end, test_start, test_end in windows:
            assert train_start < train_end
            assert train_end == test_start
            assert test_start < test_end
            assert (train_end - train_start).days == 252
            assert (test_end - test_start).days == 63
    
    def test_monte_carlo_simulation(self, backtest_engine):
        """Test Monte Carlo simulation logic."""
        import numpy as np
        
        # Simulate trades
        trades = [
            {"net_pnl": 100}, {"net_pnl": -50}, {"net_pnl": 200},
            {"net_pnl": -30}, {"net_pnl": 150}, {"net_pnl": -20},
        ]
        
        runs = 1000
        initial_balance = 100000
        
        final_equities = []
        max_drawdowns = []
        
        for _ in range(runs):
            resampled = np.random.choice(trades, size=len(trades), replace=True)
            equity = initial_balance
            curve = [equity]
            max_dd = 0
            peak = equity
            
            for trade in resampled:
                equity += trade["net_pnl"]
                curve.append(equity)
                if equity > peak:
                    peak = equity
                dd = (peak - equity) / peak if peak > 0 else 0
                max_dd = max(max_dd, dd)
            
            final_equities.append(equity)
            max_drawdowns.append(max_dd)
        
        # Verify statistics
        assert len(final_equities) == runs
        assert len(max_drawdowns) == runs
        assert np.mean(final_equities) > 0
        assert np.max(max_drawdowns) >= 0


class TestBacktestConfig:
    """Tests for BacktestConfig dataclass."""
    
    def test_default_values(self):
        config = BacktestConfig(
            start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2024, 12, 31, tzinfo=timezone.utc),
            timeframe=Timeframe.HOUR_1,
            symbols=["EURUSD"],
        )
        
        assert config.initial_balance == Decimal("100000")
        assert config.base_currency == "USD"
        assert config.execution_delay_ms == 50
        assert config.fill_model == "next_open"
        assert config.allow_partial_fills is True
        assert config.max_position_size_pct == 10.0
        assert config.max_positions == 10


if __name__ == "__main__":
    pytest.main([__file__, "-v"])