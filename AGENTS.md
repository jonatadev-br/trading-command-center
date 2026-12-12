# Trading Command Center — AGENTS.md

## O que é este projeto
Plataforma multi-agente de trading (10 agentes) com backend FastAPI + SQLAlchemy/SQLite, frontend React 18 + TypeScript + Tailwind (13 páginas, WebSocket), backtesting (walk-forward, Monte Carlo), paper trading, risk engine (8 regras + kill switch), 50+ indicadores, 4 fontes de dados (CSV, Stooq, Yahoo Finance, Binance) e MT5 opcional. 100% completo (todas as 10 fases).

## Estrutura principal
- `backend/app/` — FastAPI: api/, core/, models/, services/, agents/, strategies/, backtesting/, paper_trading/, risk/, data/, indicators/, mt5_connector.py
- `frontend/src/` — React: pages/ (13), components/, hooks/, services/, store/ (Zustand), types/, utils/
- `scripts/start_dev.sh` — sobe backend + frontend
- `tests/` — 5 arquivos: core, agents, risk/backtest, security, performance

## Comandos
- Backend: `cd backend && source venv/bin/activate && pytest`
- Frontend: `cd frontend && npm test` / `npm run lint`
- Dev: `./scripts/start_dev.sh` (backend :8000, frontend :5173)

## Estado atual
- Projeto concluído, sem defeitos abertos listados em PROJECT_STATUS.md
- Bugs corrigidos nesta sessão:
  1. `app/services/indicators.py:93` — `rsi()` retornava `100.00000000000001` (acima de 100). Fix: `.clip(0, 100)`.
  2. `app/services/mt5_connector.py` — `Timeframe.MINUTE_2` e `MINUTE_4` não existem no enum. Fix: removidas do dicionário TIMEFRAME_TO_MT5.
  3. `app/api/routes.py` — `RiskRuleScope` não importado. Fix: adicionado à importação de app.models.
  4. `app/core/database.py` — `get_db_session` sem `@asynccontextmanager`, falhava em `async with`. Fix: adicionado decorator.
  5. `app/main.py` — `select` não importado do sqlalchemy. Fix: adicionado.
  6. `app/models/trading.py` — `Strategy.backtest` ambíguo (múltiplos caminhos FK). Fix: adicionado `foreign_keys=[backtest_id]`. `Signal` faltava relacionamentos `agent` e `validator`. Fix: adicionados.
  7. `app/models/backtesting.py` — `Backtest.strategy` e `Backtest.optimization` ambíguos. Fix: adicionado `foreign_keys=[strategy_id]` e `primaryjoin` respectivamente.
- 8/8 testes de `test_core.py` + `test_security.py` passam.
- Servidores rodando: backend :8000, frontend :5173 (ambém acessíveis via IP da rede 192.168.1.x)
- **NÃO está no GitHub ainda** — todas as 7 correções + AGENTS.md estão locais, sem commit nem push. Último commit remoto: `7b3f4ad` (build APK Android).

## Decisões
- Stub temporários criados em backend/stubs para numba/psutil (removidos após uso) para permitir execução dos testes neste ambiente.
- `test_agents.py`, `test_risk_backtest.py`, `test_performance.py` não rodam neste ambiente (Python 3.14 no Android: sem wheels para numba/psutil/pydantic v2).