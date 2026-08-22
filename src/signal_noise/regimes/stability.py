"""Regime-conditional stability analysis: classify each observation into a
volatility bucket and a liquidity bucket (per configs/regimes.yaml's
thresholds), then report a candidate's performance conditional on each
regime. This always runs first -- an HMM or change-point model is only
justified if this bucket-level analysis shows instability that simple
bucketing can't explain (see configs/regimes.yaml's `hmm.enabled` flag,
which stays False until that trigger condition is documented and met).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def classify_volatility_bucket(volatility: float, low_max: float, medium_max: float) -> str:
    """Boundaries are inclusive on the lower bucket: volatility == low_max
    is still "low", matching how a threshold config is naturally read
    ("low" means at or below this cutoff)."""
    if volatility < 0:
        raise ValueError(f"volatility must be >= 0, got {volatility}")
    if volatility <= low_max:
        return "low"
    if volatility <= medium_max:
        return "medium"
    return "high"


def classify_liquidity_bucket(depth: float, thin_max: float, medium_max: float) -> str:
    if depth < 0:
        raise ValueError(f"depth must be >= 0, got {depth}")
    if depth <= thin_max:
        return "thin"
    if depth <= medium_max:
        return "medium"
    return "deep"


def tag_regimes(
    volatility: list[float],
    liquidity_depth: list[float],
    *,
    vol_low_max: float,
    vol_medium_max: float,
    liq_thin_max: float,
    liq_medium_max: float,
) -> list[str]:
    """One combined regime label per observation, e.g. "low_deep",
    "high_thin". `volatility` and `liquidity_depth` must be the same
    length and index-aligned."""
    if len(volatility) != len(liquidity_depth):
        raise ValueError("volatility and liquidity_depth must be the same length")
    labels = []
    for vol, depth in zip(volatility, liquidity_depth, strict=True):
        vol_bucket = classify_volatility_bucket(vol, vol_low_max, vol_medium_max)
        liq_bucket = classify_liquidity_bucket(depth, liq_thin_max, liq_medium_max)
        labels.append(f"{vol_bucket}_{liq_bucket}")
    return labels


@dataclass(frozen=True)
class RegimeStats:
    regime: str
    n: int
    mean_return: float
    std_return: float | None
    sharpe: float | None  # None when n < 2 (undefined / unreliable)


def regime_conditional_stats(returns: list[float], regime_labels: list[str]) -> list[RegimeStats]:
    """Per-regime count, mean return, std, and Sharpe ratio. A regime with
    fewer than 2 observations gets std=None, sharpe=None rather than a
    divide-by-zero or a misleadingly precise number from a single sample."""
    if len(returns) != len(regime_labels):
        raise ValueError("returns and regime_labels must be the same length")

    by_regime: dict[str, list[float]] = {}
    for value, label in zip(returns, regime_labels, strict=True):
        by_regime.setdefault(label, []).append(value)

    stats = []
    for regime, values in sorted(by_regime.items()):
        arr = np.asarray(values, dtype=float)
        n = len(arr)
        mean_return = float(arr.mean())
        if n < 2:
            stats.append(RegimeStats(regime, n, mean_return, None, None))
            continue
        std = float(arr.std(ddof=1))
        sharpe = mean_return / std if std > 0 else None
        stats.append(RegimeStats(regime, n, mean_return, std, sharpe))
    return stats


def is_stable_across_regimes(
    stats: list[RegimeStats], *, min_observations_per_regime: int = 10
) -> bool:
    """A minimal, explicit stability check: every regime with enough
    observations to trust a Sharpe estimate must show a *non-negative*
    mean return. This deliberately does not attempt a statistical test
    across regimes (that would need its own multiple-testing treatment) --
    it is a coarse first filter, matching the roadmap's requirement to run
    the bucket-level analysis before considering anything more elaborate.
    """
    eligible = [s for s in stats if s.n >= min_observations_per_regime]
    if not eligible:
        return False
    return all(s.mean_return >= 0 for s in eligible)
