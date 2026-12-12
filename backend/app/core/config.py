"""Configuration management for Trading Command Center."""

import os
from pathlib import Path
from functools import lru_cache
from typing import Optional, List, Any
from pydantic import BaseSettings, Field, root_validator
import yaml


class Settings(BaseSettings):
    """Application settings loaded from environment variables and config.yaml."""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"

    # Application
    app_name: str = "Trading Command Center"
    app_version: str = "1.0.0"
    environment: str = "development"
    debug: bool = True
    secret_key: str = Field(..., min_length=32)
    api_prefix: str = "/api/v1"

    # Database
    database_url: str = "sqlite+aiosqlite:///./data/trading.db"
    database_echo: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    ws_port: int = 8001

    # Data Sources
    yahoo_finance_enabled: bool = True
    yahoo_finance_timeout: int = 30
    stooq_enabled: bool = True
    stooq_timeout: int = 30
    binance_enabled: bool = True
    binance_api_key: Optional[str] = None
    binance_api_secret: Optional[str] = None
    binance_testnet: bool = True
    alpha_vantage_enabled: bool = False
    alpha_vantage_api_key: Optional[str] = None
    twelve_data_enabled: bool = False
    twelve_data_api_key: Optional[str] = None
    mt5_enabled: bool = False
    mt5_login: Optional[int] = None
    mt5_password: Optional[str] = None
    mt5_server: Optional[str] = None
    mt5_path: Optional[str] = None

    # Binance Live Execution (Real Trading)
    binance_live_api_key: Optional[str] = None
    binance_live_api_secret: Optional[str] = None
    binance_live_testnet: bool = True
    binance_live_symbols: str = "BTCUSDT,ETHUSDT,BNBUSDT"

    # AI/LLM
    ollama_enabled: bool = False
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    openai_enabled: bool = False
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o-mini"

    # Risk Management
    max_daily_loss_pct: float = 2.0
    max_drawdown_pct: float = 10.0
    max_risk_per_trade_pct: float = 1.0
    max_portfolio_exposure_pct: float = 80.0
    max_leverage: float = 10.0
    max_consecutive_losses: int = 5

    # Backtesting
    default_spread_pips: float = 1.0
    default_commission_per_lot: float = 5.0
    default_slippage_pips: float = 0.5

    # Paper Trading
    paper_trading_enabled: bool = True
    initial_balance: float = 100000.0
    base_currency: str = "USD"

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    audit_log_enabled: bool = True

    # CORS
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )

    # WebSocket
    ws_heartbeat_interval: int = 30
    ws_max_message_size: int = 1048576

    @root_validator(pre=True)
    def parse_cors_origins(cls, values):
        cors = values.get("cors_origins")
        if isinstance(cors, str):
            values["cors_origins"] = [origin.strip() for origin in cors.split(",")]
        
        # Convert empty strings to None for optional integer fields
        for key in ["mt5_login"]:
            if key in values and values[key] == "":
                values[key] = None
        return values


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


def load_yaml_config(config_path: Optional[str] = None) -> dict:
    """Load configuration from YAML file."""
    if config_path is None:
        config_path = os.getenv("CONFIG_PATH", "config/config.yaml")

    path = Path(config_path)
    if not path.exists():
        return {}

    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def merge_configs(base: dict, override: dict) -> dict:
    """Recursively merge two configuration dictionaries."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_configs(result[key], value)
        else:
            result[key] = value
    return result