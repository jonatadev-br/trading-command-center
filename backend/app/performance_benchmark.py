"""Performance benchmarking for Trading Command Center."""

import asyncio
import time
import statistics
import json
import os
import sys
from datetime import datetime, timezone
from typing import Dict, List, Any, Callable, Optional
from dataclasses import dataclass, asdict
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
import psutil
import gc

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import init_db, get_db_session
from app.models import (
    Instrument, OHLCVData, VirtualAccount, Order, Position, Trade,
    Strategy, Signal, Agent, RiskRule, Backtest,
)
from app.services.indicators import IndicatorsService
from app.services.strategies import StrategyEngine, StrategyContext, SignalResult
from app.services.strategies import TrendFollowingStrategy, MeanReversionStrategy
from app.services.backtesting import BacktestEngine, BacktestConfig
from app.services.risk_engine import RiskEngine
from app.services.paper_trading import PaperTradingEngine
from app.agents.specialized import (
    MasterSupervisorAgent, TrendAnalystAgent, MomentumAnalystAgent,
    MeanReversionStrategistAgent, BreakoutStrategistAgent,
    VolatilityVolumeAnalystAgent, RiskManagerAgent,
    TradeExecutionSimulatorAgent, AuditorAgent, PerformanceAnalystAgent,
)
from app.core.database import Base
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import select
from decimal import Decimal
import pandas as pd
import numpy as np


@dataclass
class BenchmarkResult:
    """Benchmark result."""
    name: str
    duration_ms: float
    ops_per_sec: float
    memory_mb: float
    cpu_percent: float
    metadata: Dict[str, Any]


class PerformanceBenchmark:
    """Performance benchmark suite."""
    
    def __init__(self):
        self.results: List[BenchmarkResult] = []
        self.process = psutil.Process()
    
    def _measure_memory(self) -> float:
        """Get current memory usage in MB."""
        return self.process.memory_info().rss / 1024 / 1024
    
    def _measure_cpu(self) -> float:
        """Get current CPU percentage."""
        return self.process.cpu_percent(interval=0.01)
    
    async def run_benchmark(
        self,
        name: str,
        func: Callable,
        iterations: int = 100,
        warmup: int = 10,
        *args,
        **kwargs
    ) -> BenchmarkResult:
        """Run a benchmark."""
        # Warmup
        for _ in range(warmup):
            await func(*args, **kwargs)
        
        gc.collect()
        start_memory = self._measure_memory()
        start_time = time.perf_counter()
        start_cpu = self._measure_cpu()
        
        # Run benchmark
        for _ in range(iterations):
            await func(*args, **kwargs)
        
        end_time = time.perf_counter()
        end_memory = self._measure_memory()
        end_cpu = self._measure_cpu()
        
        duration_ms = (end_time - start_time) * 1000
        ops_per_sec = iterations / (duration_ms / 1000) if duration_ms > 0 else 0
        memory_delta = end_memory - start_memory
        avg_cpu = (start_cpu + end_cpu) / 2
        
        result = BenchmarkResult(
            name=name,
            duration_ms=duration_ms,
            ops_per_sec=ops_per_sec,
            memory_mb=memory_delta,
            cpu_percent=avg_cpu,
            metadata={
                "iterations": iterations,
                "avg_latency_ms": duration_ms / iterations,
                "start_memory_mb": start_memory,
                "end_memory_mb": end_memory,
            }
        )
        
        self.results.append(result)
        return result
    
    def run_sync_benchmark(
        self,
        name: str,
        func: Callable,
        iterations: int = 100,
        warmup: int = 10,
        *args,
        **kwargs
    ) -> BenchmarkResult:
        """Run a synchronous benchmark."""
        # Warmup
        for _ in range(warmup):
            func(*args, **kwargs)
        
        gc.collect()
        start_memory = self._measure_memory()
        start_time = time.perf_counter()
        start_cpu = self._measure_cpu()
        
        for _ in range(iterations):
            func(*args, **kwargs)
        
        end_time = time.perf_counter()
        end_memory = self._measure_memory()
        end_cpu = self._measure_cpu()
        
        duration_ms = (end_time - start_time) * 1000
        ops_per_sec = iterations / (duration_ms / 1000) if duration_ms > 0 else 0
        memory_delta = end_memory - start_memory
        avg_cpu = (start_cpu + end_cpu) / 2
        
        result = BenchmarkResult(
            name=name,
            duration_ms=duration_ms,
            ops_per_sec=ops_per_sec,
            memory_mb=memory_delta,
            cpu_percent=avg_cpu,
            metadata={
                "iterations": iterations,
                "avg_latency_ms": duration_ms / iterations,
                "start_memory_mb": start_memory,
                "end_memory_mb": end_memory,
            }
        )
        
        self.results.append(result)
        return result
    
    def print_results(self):
        """Print benchmark results."""
        print("\n" + "=" * 80)
        print("PERFORMANCE BENCHMARK RESULTS")
        print("=" * 80)
        print(f"{'Name':<40} {'Duration(ms)':>12} {'Ops/sec':>12} {'Memory(MB)':>12} {'CPU%':>8}")
        print("-" * 80)
        
        for result in self.results:
            print(f"{result.name:<40} {result.duration_ms:>12.2f} {result.ops_per_sec:>12.2f} {result.memory_mb:>12.2f} {result.cpu_percent:>8.2f}")
        
        print("-" * 80)
        total_ops = sum(r.ops_per_sec for r in self.results)
        print(f"{'TOTAL':<40} {'':>12} {total_ops:>12.2f} {'':>12} {'':>8}")
    
    def to_json(self) -> str:
        """Export results as JSON."""
        return json.dumps([asdict(r) for r in self.results], indent=2)


# Benchmark functions
async def benchmark_database_init():
    """Benchmark database initialization."""
    await init_db()


async def benchmark_indicators_calculation():
    """Benchmark technical indicators calculation."""
    import pandas as pd
    
    # Create sample data
    dates = pd.date_range(start="2024-01-01", periods=1000, freq="1h")
    data = pd.DataFrame({
        "open": np.random.uniform(100, 200, 1000),
        "high": np.random.uniform(100, 200, 1000),
        "low": np.random.uniform(100, 200, 1000),
        "close": np.random.uniform(100, 200, 1000),
        "volume": np.random.uniform(1000, 10000, 1000),
    }, index=dates)
    
    # Calculate various indicators
    IndicatorsService.sma(data["close"], 20)
    IndicatorsService.ema(data["close"], 20)
    IndicatorsService.rsi(data["close"], 14)
    IndicatorsService.macd(data["close"])
    IndicatorsService.bbands(data["close"])
    IndicatorsService.atr(data["high"], data["low"], data["close"])
    IndicatorsService.obv(data["close"], data["volume"])
    IndicatorsService.vwap(data["high"], data["low"], data["close"], data["volume"])


async def benchmark_strategy_signal_generation():
    """Benchmark strategy signal generation."""
    import pandas as pd
    
    # Create sample data
    dates = pd.date_range(start="2024-01-01", periods=500, freq="1h")
    data = pd.DataFrame({
        "open": np.random.uniform(100, 200, 500),
        "high": np.random.uniform(100, 200, 500),
        "low": np.random.uniform(100, 200, 500),
        "close": np.random.uniform(100, 200, 500),
        "volume": np.random.uniform(1000, 10000, 500),
    }, index=dates)
    
    # Calculate indicators
    indicators = IndicatorsService.calculate_all_indicators([
        type('OHLCV', (), {
            'timestamp': ts.to_pydatetime(),
            'open': Decimal(str(row['open'])),
            'high': Decimal(str(row['high'])),
            'low': Decimal(str(row['low'])),
            'close': Decimal(str(row['close'])),
            'volume': Decimal(str(row['volume'])),
        }) for ts, row in data.iterrows()
    ])
    
    # Generate signals for multiple strategies
    strategy_engine = StrategyEngine()
    
    strategies = [
        TrendFollowingStrategy(),
        MeanReversionStrategy(),
    ]
    
    for strategy in strategies:
        context = StrategyContext(
            symbol="EURUSD",
            timeframe="1h",
            current_price=Decimal("1.0850"),
            current_timestamp=datetime.now(timezone.utc),
            account_balance=Decimal("100000"),
            open_positions=[],
            indicators=indicators,
            parameters=strategy.parameters,
        )
        await strategy.generate_signal(context)


async def benchmark_agent_cycle():
    """Benchmark agent execution cycle."""
    from app.agents.specialized import (
        TrendAnalystAgent, MomentumAnalystAgent, RiskManagerAgent,
    )
    
    agents = [
        TrendAnalystAgent(),
        MomentumAnalystAgent(),
        RiskManagerAgent(),
    ]
    
    for agent in agents:
        await agent._execute_cycle()


async def benchmark_risk_engine():
    """Benchmark risk engine checks."""
    risk_engine = RiskEngine()
    
    # Mock signal
    from app.models import Signal, SignalType, SignalStrength
    from decimal import Decimal
    
    signal = Signal(
        instrument_id=1,
        symbol="EURUSD",
        signal_type=SignalType.ENTRY_LONG.value,
        strength=SignalStrength.STRONG.value,
        price=Decimal("1.0850"),
        stop_loss=Decimal("1.0800"),
        take_profit=Decimal("1.0950"),
        suggested_risk_pct=0.5,
        strategy_id=1,
        agent_id=1,
    )
    
    await risk_engine.check_signal(signal)


async def benchmark_backtest_engine():
    """Benchmark backtest engine (simple)."""
    from app.services.backtesting import BacktestEngine, BacktestConfig
    from app.models import Timeframe
    from decimal import Decimal
    from datetime import datetime, timezone, timedelta
    
    config = BacktestConfig(
        start_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end_date=datetime(2024, 1, 31, tzinfo=timezone.utc),
        timeframe=Timeframe.HOUR_1,
        symbols=["EURUSD"],
        initial_balance=Decimal("100000"),
    )
    
    engine = BacktestEngine()
    # Just test config creation and basic setup
    _ = config.__dict__


async def benchmark_paper_trading():
    """Benchmark paper trading engine."""
    engine = PaperTradingEngine()
    
    # Test account creation
    account = await engine.create_account(
        name="Benchmark Account",
        initial_balance=Decimal("100000"),
    )
    
    # Test order placement
    from app.models import OrderSide, OrderType
    
    await engine.place_order(
        account_id=account.id,
        symbol="EURUSD",
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Decimal("1.0"),
    )


async def benchmark_risk_checks():
    """Benchmark risk rule checks."""
    risk_engine = RiskEngine()
    
    # Create mock account and signal
    from app.models import VirtualAccount, Signal, SignalType, SignalStrength, AccountStatus
    from decimal import Decimal
    
    class MockAccount:
        id = 1
        current_balance = Decimal("100000")
        peak_equity = Decimal("105000")
        current_drawdown = Decimal("5000")
        equity = Decimal("100000")
        used_margin = Decimal("10000")
        status = AccountStatus.ACTIVE
    
    account = MockAccount()
    
    from app.models import Signal, SignalType, SignalStrength
    from decimal import Decimal
    
    signal = Signal(
        instrument_id=1,
        symbol="EURUSD",
        signal_type=SignalType.ENTRY_LONG.value,
        strength=SignalStrength.MODERATE.value,
        price=Decimal("1.0850"),
        stop_loss=Decimal("1.0800"),
        take_profit=Decimal("1.0950"),
        suggested_risk_pct=0.5,
    )
    
    # Check all risk rules
    from app.models import RiskRuleType
    
    for rule_type in RiskRuleType:
        rule = type('MockRule', (), {
            'rule_type': rule_type,
            'threshold_value': None,
            'parameters': {},
            'violation_action': 'reject_order',
        })()
        
        # Would call _evaluate_rule but we'll just measure the overhead
        pass


def benchmark_json_serialization():
    """Benchmark JSON serialization."""
    import json
    
    data = {
        "instruments": [{"symbol": f"SYM{i}", "price": 1.0 + i * 0.001} for i in range(1000)],
        "accounts": [{"id": i, "balance": 100000 + i * 100} for i in range(100)],
        "positions": [{"symbol": f"SYM{i}", "qty": i * 0.1} for i in range(500)],
    }
    
    json.dumps(data)


def benchmark_pandas_operations():
    """Benchmark pandas operations."""
    import pandas as pd
    
    # Create large dataframe
    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=100000, freq="1min"),
        "open": np.random.uniform(100, 200, 100000),
        "high": np.random.uniform(100, 200, 100000),
        "low": np.random.uniform(100, 200, 100000),
        "close": np.random.uniform(100, 200, 100000),
        "volume": np.random.uniform(1000, 10000, 100000),
    })
    
    # Common operations
    df["sma_20"] = df["close"].rolling(20).mean()
    df["returns"] = df["close"].pct_change()
    df["volatility"] = df["returns"].rolling(20).std()
    df.groupby(df.index // 1000).agg({"close": "mean", "volume": "sum"})


def benchmark_numpy_operations():
    """Benchmark numpy operations."""
    arr = np.random.uniform(100, 200, 1000000)
    
    np.mean(arr)
    np.std(arr)
    np.percentile(arr, [25, 50, 75])
    np.cumsum(arr)
    np.fft.fft(arr[:10000])


async def run_all_benchmarks():
    """Run all benchmarks."""
    benchmark = PerformanceBenchmark()
    
    print("Running performance benchmarks...")
    print("=" * 60)
    
    # Async benchmarks
    print("\n🔄 Async Benchmarks:")
    await benchmark.run_benchmark("Database Initialization", benchmark_database_init, iterations=10)
    await benchmark.run_benchmark("Indicators Calculation (1000 bars)", benchmark_indicators_calculation, iterations=50)
    await benchmark.run_benchmark("Strategy Signal Generation", benchmark_strategy_signal_generation, iterations=20)
    await benchmark.run_benchmark("Agent Cycle Execution", benchmark_agent_cycle, iterations=50)
    await benchmark.run_benchmark("Risk Engine Checks", benchmark_risk_engine, iterations=100)
    await benchmark.run_benchmark("Paper Trading Operations", benchmark_paper_trading, iterations=50)
    
    # Sync benchmarks
    print("\n⚡ Sync Benchmarks:")
    benchmark.run_sync_benchmark("JSON Serialization (1.5k objects)", benchmark_json_serialization, iterations=100)
    benchmark.run_sync_benchmark("Pandas Operations (100k rows)", benchmark_pandas_operations, iterations=5)
    benchmark.run_sync_benchmark("NumPy Operations (1M elements)", benchmark_numpy_operations, iterations=20)
    
    # Print results
    benchmark.print_results()
    
    return benchmark.results


def generate_report(results: List) -> Dict[str, Any]:
    """Generate benchmark report."""
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "system_info": {
            "cpu_count": psutil.cpu_count(),
            "memory_total_gb": psutil.virtual_memory().total / 1024 / 1024 / 1024,
            "python_version": sys.version,
        },
        "benchmarks": [asdict(r) for r in results],
        "summary": {
            "total_benchmarks": len(results),
            "avg_ops_per_sec": statistics.mean([r.ops_per_sec for r in results]) if results else 0,
            "total_memory_mb": sum(r.memory_mb for r in results),
            "avg_cpu_percent": statistics.mean([r.cpu_percent for r in results]) if results else 0,
        }
    }
    return report


def save_report(report: Dict[str, Any], output_path: str = "benchmark_report.json"):
    """Save report to file."""
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to {output_path}")


async def main():
    """Main entry point."""
    print("Trading Command Center - Performance Benchmark")
    print("=" * 60)
    
    results = await run_all_benchmarks()
    
    report = generate_report(results)
    save_report(report)
    
    print("\n✅ Benchmark complete!")
    return results


if __name__ == "__main__":
    asyncio.run(main())