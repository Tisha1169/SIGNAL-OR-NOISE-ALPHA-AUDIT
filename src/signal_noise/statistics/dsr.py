"""Deflated Sharpe Ratio (DSR), implemented from its derivation in Bailey &
Lopez de Prado, "The Deflated Sharpe Ratio: Correcting for Selection Bias,
Backtest Overfitting and Non-Normality" (2014), building on the
Probabilistic Sharpe Ratio (PSR) from Bailey & Lopez de Prado (2012).

This is a from-scratch implementation of the DSR formula itself; it uses
scipy.stats.norm only as the standard-normal CDF/PPF primitive (a
generic statistical building block, not a substitute for the DSR/PSR
derivation). See docs/dsr.md for the full derivation and assumptions.

Core idea in two steps:

1. PSR(SR*): the probability that the *true* Sharpe ratio exceeds a
   benchmark SR*, given an observed (estimated) Sharpe ratio, adjusted for
   the skewness and kurtosis of the underlying return distribution (a
   non-normal return series makes the Sharpe ratio estimator itself
   noisier than the textbook sqrt(n) standard error assumes).

2. DSR: PSR evaluated with SR* set to the *expected maximum* Sharpe ratio
   that would arise from N independent trials under the null hypothesis
   of zero true skill (accounting for the variance of Sharpe estimates
   across those trials). This is exactly the selection-bias / multiple-
   testing correction: a signal is only credited for beating what pure
   luck across N candidates would already produce.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import norm

_EULER_MASCHERONI = 0.5772156649015329


def sharpe_ratio(returns: np.ndarray) -> float:
    """Per-observation (unannualized) Sharpe ratio: mean / std of returns.
    Annualize outside this function if needed -- the DSR/PSR formulas below
    are derived in per-observation units and annualizing beforehand would
    silently break the `n_obs` term's meaning."""
    returns = np.asarray(returns, dtype=float)
    std = returns.std(ddof=1)
    if std == 0:
        raise ValueError("cannot compute Sharpe ratio: zero return variance")
    return float(returns.mean() / std)


def skewness(returns: np.ndarray) -> float:
    """Sample skewness (third standardized moment, population convention)."""
    returns = np.asarray(returns, dtype=float)
    n = len(returns)
    if n < 3:
        raise ValueError("need at least 3 observations for skewness")
    centered = returns - returns.mean()
    m2 = np.mean(centered**2)
    m3 = np.mean(centered**3)
    return float(m3 / m2**1.5)


def kurtosis(returns: np.ndarray) -> float:
    """Sample kurtosis (fourth standardized moment, RAW convention: a
    normal distribution has kurtosis = 3, not 0). The DSR/PSR formulas
    below expect this raw convention -- they subtract 3 internally."""
    returns = np.asarray(returns, dtype=float)
    n = len(returns)
    if n < 4:
        raise ValueError("need at least 4 observations for kurtosis")
    centered = returns - returns.mean()
    m2 = np.mean(centered**2)
    m4 = np.mean(centered**4)
    return float(m4 / m2**2)


def probabilistic_sharpe_ratio(
    observed_sr: float,
    benchmark_sr: float,
    n_obs: int,
    skew: float = 0.0,
    raw_kurtosis: float = 3.0,
) -> float:
    """PSR(SR*): P(true Sharpe > benchmark_sr | observed_sr, n_obs, skew,
    raw_kurtosis). Reduces to a plain z-test when skew=0, raw_kurtosis=3
    (normal returns)."""
    if n_obs < 2:
        raise ValueError("n_obs must be >= 2")
    excess_kurtosis = raw_kurtosis - 3.0
    denom = 1 - skew * observed_sr + (excess_kurtosis / 4.0) * observed_sr**2
    if denom <= 0:
        raise ValueError(
            f"non-positive PSR denominator ({denom}); observed_sr/skew/kurtosis "
            "combination is degenerate for this formula"
        )
    z = (observed_sr - benchmark_sr) * math.sqrt(n_obs - 1) / math.sqrt(denom)
    return float(norm.cdf(z))


def expected_max_sharpe_ratio(sharpe_variance: float, n_trials: int) -> float:
    """E[max SR] across `n_trials` independent trials under the null of
    zero true Sharpe, given the variance of Sharpe-ratio estimates across
    those trials. With a single trial there is no selection effect, so the
    benchmark is 0 by definition (avoids the formula's z1 term blowing up
    at n_trials=1, where 1 - 1/n_trials = 0)."""
    if n_trials < 1:
        raise ValueError("n_trials must be >= 1")
    if sharpe_variance < 0:
        raise ValueError("sharpe_variance must be >= 0")
    if n_trials == 1:
        return 0.0
    z1 = norm.ppf(1 - 1.0 / n_trials)
    z2 = norm.ppf(1 - 1.0 / (n_trials * math.e))
    return math.sqrt(sharpe_variance) * (
        (1 - _EULER_MASCHERONI) * z1 + _EULER_MASCHERONI * z2
    )


def deflated_sharpe_ratio(
    observed_sr: float,
    n_obs: int,
    sharpe_variance: float,
    n_trials: int,
    skew: float = 0.0,
    raw_kurtosis: float = 3.0,
) -> float:
    """DSR: the probability that `observed_sr` reflects genuine skill
    rather than the best-of-N draw one would expect from `n_trials`
    independent candidates with no true skill at all."""
    benchmark_sr = expected_max_sharpe_ratio(sharpe_variance, n_trials)
    return probabilistic_sharpe_ratio(observed_sr, benchmark_sr, n_obs, skew, raw_kurtosis)
