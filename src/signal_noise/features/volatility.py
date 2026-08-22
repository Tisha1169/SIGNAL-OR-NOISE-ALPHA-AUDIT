"""Realized-volatility features computed from a mid-price (or any price)
series, built entirely on signal_noise.features.temporal's trailing-window
primitives -- causal by construction."""

from __future__ import annotations

import polars as pl

from signal_noise.features import temporal


def realized_volatility(price: pl.Series, window: int, return_lag: int = 1) -> pl.Series:
    """Trailing standard deviation of `return_lag`-step log returns over the
    last `window` observations."""
    returns = temporal.log_returns(price, k=return_lag)
    return temporal.rolling_std(returns, window).alias(f"realized_volatility_{window}")


def realized_range(price: pl.Series, window: int) -> pl.Series:
    """Trailing (max - min) / mean over the last `window` observations, a
    cheap volatility proxy that doesn't require a return calculation."""
    rolling_max = price.rolling_max(window_size=window)
    rolling_min = price.rolling_min(window_size=window)
    rolling_mean = temporal.rolling_mean(price, window)
    return ((rolling_max - rolling_min) / rolling_mean).alias(f"realized_range_{window}")
