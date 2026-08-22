"""Generic causal (trailing-window) transforms shared by every feature
family. Every function here uses only the current row and rows strictly
before it -- never a centered or leading window -- so that any feature
built from these primitives is leakage-safe by construction.
"""

from __future__ import annotations

import polars as pl


def lag(series: pl.Series, k: int = 1) -> pl.Series:
    """Value observed `k` rows ago (null for the first `k` rows). k must be
    >= 1: a non-positive lag would look at the current or a future row."""
    if k < 1:
        raise ValueError(f"lag must be >= 1 to stay causal, got {k}")
    return series.shift(k)


def rolling_mean(series: pl.Series, window: int) -> pl.Series:
    """Trailing rolling mean over the current row and the `window - 1` rows
    before it. Polars' rolling_mean is trailing by default (no `center`
    argument is passed), which is exactly the causal behavior required here."""
    return series.rolling_mean(window_size=window)


def rolling_std(series: pl.Series, window: int) -> pl.Series:
    return series.rolling_std(window_size=window)


def rolling_sum(series: pl.Series, window: int) -> pl.Series:
    return series.rolling_sum(window_size=window)


def diff(series: pl.Series, k: int = 1) -> pl.Series:
    """`series[t] - series[t - k]`, a causal first difference."""
    return series - lag(series, k)


def log_returns(price: pl.Series, k: int = 1) -> pl.Series:
    """`log(price[t] / price[t - k])`, a causal log return."""
    return (price / lag(price, k)).log()
