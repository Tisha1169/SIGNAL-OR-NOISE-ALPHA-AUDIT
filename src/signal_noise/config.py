"""Typed configuration loading: YAML files under configs/, with environment
variable overrides for deployment-specific values (data root, log level).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIGS_DIR = REPO_ROOT / "configs"


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIGS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing config file: {path}")
    with path.open("r") as fh:
        return yaml.safe_load(fh) or {}


class Settings(BaseSettings):
    """Environment-driven settings that override YAML defaults."""

    model_config = SettingsConfigDict(
        env_prefix="SIGNAL_NOISE_", env_file=".env", extra="ignore"
    )

    data_root: str = Field(default="data")
    log_level: str = Field(default="INFO")


class ReconnectPolicy(BaseModel):
    reconnect_initial_backoff_seconds: float
    reconnect_max_backoff_seconds: float


class DataConfig(BaseModel):
    symbols: list[str]
    rest_base_url: str
    ws_base_url: str
    depth_update_speed: str
    snapshot_limit: int
    storage_root: str
    partitions: dict[str, str]
    reconnect_initial_backoff_seconds: float
    reconnect_max_backoff_seconds: float


class BacktestConfig(BaseModel):
    holding_horizons_seconds: list[int]
    execution: dict[str, Any]
    cv: dict[str, Any]
    phase_split: dict[str, float]


class CostsConfig(BaseModel):
    fees: dict[str, float]
    spread_model: dict[str, Any]
    market_impact: dict[str, Any]
    slippage: dict[str, float]


class ExperimentsConfig(BaseModel):
    phases: list[dict[str, str]]
    multiple_testing: dict[str, Any]
    statistical_gates: dict[str, float]
    tracker: dict[str, str]


class RegimesConfig(BaseModel):
    volatility_buckets: dict[str, float]
    liquidity_buckets: dict[str, float]
    hmm: dict[str, Any]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


@lru_cache(maxsize=1)
def get_data_config() -> DataConfig:
    return DataConfig(**_load_yaml("data.yaml"))


@lru_cache(maxsize=1)
def get_backtest_config() -> BacktestConfig:
    return BacktestConfig(**_load_yaml("backtest.yaml"))


@lru_cache(maxsize=1)
def get_costs_config() -> CostsConfig:
    return CostsConfig(**_load_yaml("costs.yaml"))


@lru_cache(maxsize=1)
def get_experiments_config() -> ExperimentsConfig:
    return ExperimentsConfig(**_load_yaml("experiments.yaml"))


@lru_cache(maxsize=1)
def get_regimes_config() -> RegimesConfig:
    return RegimesConfig(**_load_yaml("regimes.yaml"))
