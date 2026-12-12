# Trading Command Center

A professional, modular, expandable multi-agent AI trading platform for multi-market analysis, strategy development, backtesting, and simulated trading.

## Features

- **Multi-Market Support**: Forex, Precious Metals, Stock Indices, Stocks, Cryptocurrencies, Futures
- **10 Specialized AI Agents**: Master Supervisor, Trend Analyst, Momentum Analyst, Mean Reversion Strategist, Breakout Strategist, Volatility Analyst, Risk Manager, Trade Execution Simulator, Auditor, Performance Analyst
- **Advanced Backtesting**: Walk-forward analysis, Monte Carlo simulations, out-of-sample testing
- **Paper Trading**: Virtual accounts with realistic execution simulation
- **Risk Management**: Centralized risk engine with kill switch
- **Professional Dashboard**: Dark-themed command center with real-time updates
- **Zero-Cost**: Runs locally with free data sources

## Quick Start

### Development Mode

```bash
# Clone and enter project
cd trading-command-center

# Run development setup
./scripts/start_dev.sh
```

This will:
1. Set up Python virtual environment and install dependencies
2. Set up Node.js frontend dependencies
3. Initialize SQLite database
4. Start backend on http://localhost:8000
5. Start frontend on http://localhost:5173

### Production Mode (Docker)

```bash
# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Build and start
./scripts/start_prod.sh
```

Access points:
- Frontend: http://localhost
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Architecture

```
trading-command-center/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── api/            # REST API endpoints
│   │   ├── core/           # Configuration, database, security
│   │   ├── models/         # SQLAlchemy models
│   │   ├── services/       # Business logic services
│   │   ├── agents/         # Multi-agent system
│   │   ├── strategies/     # Strategy framework
│   │   ├── backtesting/    # Backtesting engine
│   │   ├── paper_trading/  # Paper trading engine
│   │   ├── risk/           # Risk management
│   │   ├── data/           # Data ingestion
│   │   ├── indicators/     # Technical indicators
│   │   ├── portfolio/      # Portfolio management
│   │   └── audit/          # Audit logging
│   └── tests/
├── frontend/               # React + TypeScript dashboard
│   ├── src/
│   │   ├── components/     # Reusable UI components
│   │   ├── pages/          # Page components
│   │   ├── hooks/          # Custom React hooks
│   │   ├── services/       # API services
│   │   ├── store/          # State management (Zustand)
│   │   ├── types/          # TypeScript types
│   │   └── utils/          # Utility functions
│   └── public/
├── data/                   # Local data storage
├── config/                 # Configuration files
├── docs/                   # Documentation
├── scripts/                # Utility scripts
└── docker-compose.yml
```

## The 10 Agents

| Agent | ID | Role | Priority |
|-------|-----|------|----------|
| Master Supervisor | AGENT_01 | System coordination & oversight | 1 |
| Trend Analyst | AGENT_02 | Multi-timeframe trend analysis | 2 |
| Momentum Analyst | AGENT_03 | RSI, MACD, Stochastic analysis | 3 |
| Mean Reversion Strategist | AGENT_04 | Bollinger Bands, statistical extremes | 4 |
| Breakout Strategist | AGENT_05 | Channel breakouts, volume confirmation | 5 |
| Volatility & Volume Analyst | AGENT_06 | Regime detection, volume analysis | 6 |
| Risk Manager | AGENT_07 | Risk limits, signal validation | 1 (veto) |
| Trade Execution Simulator | AGENT_08 | Order execution, position management | 7 |
| Auditor | AGENT_09 | Comprehensive audit logging | 8 |
| Performance Analyst | AGENT_10 | Strategy & agent evaluation | 9 |

## Data Sources

- **Yahoo Finance** (free, rate limited)
- **Stooq** (free, no API key)
- **Binance** (free public endpoints)
- **CSV Import** (local files)
- **Alpha Vantage** (optional, free tier)
- **Twelve Data** (optional, free tier)

## Risk Management

The Risk Manager agent has absolute authority to reject trading signals. It enforces:

- Maximum daily loss percentage
- Maximum drawdown
- Maximum risk per trade
- Portfolio exposure limits
- Leverage limits
- Consecutive loss limits
- Correlation monitoring
- Margin level monitoring
- Emergency kill switch

## Backtesting

- Simple historical simulation
- Walk-forward analysis
- Monte Carlo simulation
- Parameter optimization
- Transaction costs (spread, commission, slippage)
- Out-of-sample testing

## Paper Trading

- Virtual accounts with configurable starting balance
- Realistic order execution (latency, slippage, partial fills)
- Stop loss / take profit management
- Position tracking and P&L calculation
- Equity curve tracking

## Dashboard Pages

1. **Command Center** - Main dashboard with equity curve, agent status, quick stats
2. **Agents** - Monitor and control all 10 agents
3. **Markets** - Browse instruments, view real-time data
4. **Strategies** - Manage and analyze trading strategies
5. **Backtesting Lab** - Create and run backtests
6. **Paper Trading** - Virtual accounts, positions, orders
7. **Portfolio** - Allocation, performance, risk metrics
8. **Risk Management** - Rules, violations, account risk
9. **Trade History** - Complete trade log with filters
10. **Reports** - Generate performance reports
11. **Data Sources** - Manage data providers, import CSV
12. **System Logs** - Real-time agent and system logs
13. **Settings** - Comprehensive configuration

## Configuration

Key configuration files:

- `backend/.env` - Environment variables
- `config/config.yaml` - Application configuration
- `frontend/.env` - Frontend environment variables

## API Documentation

When running, visit http://localhost:8000/docs for interactive API documentation (Swagger UI).

## Development

### Running Tests

```bash
# Backend tests
cd backend
source venv/bin/activate
pytest

# Frontend tests
cd frontend
npm test
```

### Code Style

```bash
# Backend
cd backend
source venv/bin/activate
black .
isort .
flake8 .

# Frontend
cd frontend
npm run lint
```

## Deployment

### Docker Compose (Recommended)

```bash
docker-compose up -d
```

### Manual Deployment

1. Set up Python 3.11+ environment
2. Install dependencies: `pip install -r backend/requirements.txt`
3. Build frontend: `cd frontend && npm run build`
4. Configure reverse proxy (nginx) to serve frontend and proxy API
5. Set up systemd services for backend

## Security

- All secrets in environment variables
- JWT authentication for API
- CORS configured for specific origins
- Rate limiting on API endpoints
- Input validation on all endpoints
- Audit logging for all actions
- Kill switch for emergency stops

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request

## License

MIT License - See LICENSE file for details.

## Disclaimer

**This software is for educational and research purposes only. It does not constitute financial advice. Past performance does not guarantee future results. Trading involves substantial risk of loss and is not suitable for every investor. Only risk capital that you can afford to lose.**

## Support

- Documentation: [docs/](docs/)
- Issues: GitHub Issues
- Discussions: GitHub Discussions

## Roadmap

- [ ] MetaTrader 5 integration
- [ ] NinjaTrader 8 integration
- [ ] Additional exchange connectors
- [ ] Machine learning strategy optimization
- [ ] Options trading support
- [ ] Social trading features
- [ ] Mobile app
- [ ] Cloud deployment templates