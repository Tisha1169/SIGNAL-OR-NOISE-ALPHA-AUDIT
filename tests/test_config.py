from signal_noise.config import (
    get_backtest_config,
    get_costs_config,
    get_data_config,
    get_experiments_config,
    get_regimes_config,
    get_settings,
)


def test_settings_defaults():
    settings = get_settings()
    assert settings.data_root == "data"
    assert settings.log_level in {"DEBUG", "INFO", "WARNING", "ERROR"}


def test_data_config_loads_real_values():
    cfg = get_data_config()
    assert "BTCUSDT" in cfg.symbols
    assert cfg.rest_base_url.startswith("https://")
    assert cfg.ws_base_url.startswith("wss://")
    assert cfg.snapshot_limit > 0
    assert "raw" in cfg.partitions


def test_backtest_config_loads_real_values():
    cfg = get_backtest_config()
    assert 1 in cfg.holding_horizons_seconds
    assert cfg.cv["n_splits"] > 0
    assert abs(sum(cfg.phase_split.values()) - 1.0) < 1e-9


def test_costs_config_loads_real_values():
    cfg = get_costs_config()
    assert cfg.fees["taker_bps"] > 0
    assert cfg.market_impact["model"] == "square_root"


def test_experiments_config_loads_real_values():
    cfg = get_experiments_config()
    phase_names = [p["name"] for p in cfg.phases]
    assert phase_names == ["explore", "freeze", "audit", "final_oos"]


def test_regimes_config_loads_real_values():
    cfg = get_regimes_config()
    assert cfg.volatility_buckets["low_max"] < cfg.volatility_buckets["medium_max"]
    assert cfg.hmm["enabled"] is False
