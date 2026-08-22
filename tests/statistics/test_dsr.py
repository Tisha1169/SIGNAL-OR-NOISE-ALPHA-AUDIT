import math

import numpy as np
import pytest
from scipy.stats import norm

from signal_noise.statistics.dsr import (
    deflated_sharpe_ratio,
    expected_max_sharpe_ratio,
    kurtosis,
    probabilistic_sharpe_ratio,
    sharpe_ratio,
    skewness,
)


def test_sharpe_ratio_basic():
    returns = np.array([0.01, 0.02, -0.01, 0.015, 0.005])
    sr = sharpe_ratio(returns)
    assert sr == pytest.approx(returns.mean() / returns.std(ddof=1))


def test_sharpe_ratio_zero_variance_raises():
    with pytest.raises(ValueError):
        sharpe_ratio(np.array([0.01, 0.01, 0.01]))


def test_skewness_symmetric_distribution_near_zero():
    rng = np.random.default_rng(42)
    symmetric = rng.normal(0, 1, size=100_000)
    assert abs(skewness(symmetric)) < 0.05


def test_skewness_matches_scipy():
    from scipy.stats import skew as scipy_skew

    returns = np.array([0.01, 0.05, -0.02, 0.03, -0.01, 0.08, -0.03])
    assert skewness(returns) == pytest.approx(scipy_skew(returns), abs=1e-9)


def test_kurtosis_normal_distribution_near_three():
    rng = np.random.default_rng(0)
    normal_returns = rng.normal(0, 1, size=200_000)
    assert kurtosis(normal_returns) == pytest.approx(3.0, abs=0.05)


def test_kurtosis_matches_scipy_raw_convention():
    from scipy.stats import kurtosis as scipy_kurtosis  # fisher=True by default -> excess

    returns = np.array([0.01, 0.05, -0.02, 0.03, -0.01, 0.08, -0.03, 0.02])
    expected_raw = scipy_kurtosis(returns, fisher=False)
    assert kurtosis(returns) == pytest.approx(expected_raw, abs=1e-9)


def test_psr_zero_benchmark_zero_sharpe_is_exactly_half():
    """Hand-computed reference case: with SR_hat = SR* = 0, the z-score is
    0 regardless of n_obs/skew/kurtosis (as long as the denominator is
    positive), so PSR must be exactly 0.5."""
    psr = probabilistic_sharpe_ratio(observed_sr=0.0, benchmark_sr=0.0, n_obs=252)
    assert psr == pytest.approx(0.5, abs=1e-12)


def test_psr_matches_hand_computed_z_score_for_normal_returns():
    """With skew=0, raw_kurtosis=3, the denominator collapses to 1 and PSR
    is exactly Phi((SR_hat - SR*) * sqrt(n-1)) -- verified directly against
    scipy.stats.norm.cdf as the ground-truth normal CDF."""
    observed_sr, benchmark_sr, n_obs = 0.5, 0.0, 101
    expected_z = (observed_sr - benchmark_sr) * math.sqrt(n_obs - 1)
    expected_psr = norm.cdf(expected_z)
    actual_psr = probabilistic_sharpe_ratio(observed_sr, benchmark_sr, n_obs)
    assert actual_psr == pytest.approx(expected_psr, abs=1e-12)


def test_psr_increases_with_sample_size_for_positive_sharpe():
    small_n = probabilistic_sharpe_ratio(observed_sr=0.3, benchmark_sr=0.0, n_obs=30)
    large_n = probabilistic_sharpe_ratio(observed_sr=0.3, benchmark_sr=0.0, n_obs=300)
    assert large_n > small_n


def test_psr_rejects_too_few_observations():
    with pytest.raises(ValueError):
        probabilistic_sharpe_ratio(0.5, 0.0, n_obs=1)


def test_expected_max_sharpe_single_trial_is_zero():
    assert expected_max_sharpe_ratio(sharpe_variance=1.0, n_trials=1) == 0.0


def test_expected_max_sharpe_matches_hand_computed_formula():
    """Cross-checked directly against the closed-form E[max SR] expression,
    using scipy.stats.norm.ppf as the ground-truth normal quantile function."""
    sharpe_variance, n_trials = 1.0, 20
    euler_mascheroni = 0.5772156649015329
    z1 = norm.ppf(1 - 1.0 / n_trials)
    z2 = norm.ppf(1 - 1.0 / (n_trials * math.e))
    expected = math.sqrt(sharpe_variance) * ((1 - euler_mascheroni) * z1 + euler_mascheroni * z2)
    actual = expected_max_sharpe_ratio(sharpe_variance, n_trials)
    assert actual == pytest.approx(expected, abs=1e-12)


def test_expected_max_sharpe_increases_with_more_trials():
    few = expected_max_sharpe_ratio(sharpe_variance=1.0, n_trials=5)
    many = expected_max_sharpe_ratio(sharpe_variance=1.0, n_trials=500)
    assert many > few


def test_expected_max_sharpe_rejects_negative_variance():
    with pytest.raises(ValueError):
        expected_max_sharpe_ratio(sharpe_variance=-1.0, n_trials=10)


def test_expected_max_sharpe_rejects_zero_trials():
    with pytest.raises(ValueError):
        expected_max_sharpe_ratio(sharpe_variance=1.0, n_trials=0)


def test_dsr_with_one_trial_equals_psr_against_zero_benchmark():
    dsr = deflated_sharpe_ratio(
        observed_sr=0.4, n_obs=252, sharpe_variance=1.0, n_trials=1
    )
    psr = probabilistic_sharpe_ratio(observed_sr=0.4, benchmark_sr=0.0, n_obs=252)
    assert dsr == pytest.approx(psr, abs=1e-12)


def test_dsr_strictly_decreases_as_trial_count_grows():
    """The central multiple-testing property: the same observed Sharpe
    ratio must become LESS credible as more independent candidates were
    tried, because the bar (expected max SR under the null) rises."""
    dsr_few = deflated_sharpe_ratio(
        observed_sr=0.5, n_obs=252, sharpe_variance=1.0, n_trials=5
    )
    dsr_many = deflated_sharpe_ratio(
        observed_sr=0.5, n_obs=252, sharpe_variance=1.0, n_trials=500
    )
    assert dsr_many < dsr_few


def test_dsr_of_zero_skill_candidate_among_many_trials_is_low():
    """A candidate with zero true Sharpe, tested among many trials, should
    have a low DSR -- it should NOT look like a genuine discovery."""
    dsr = deflated_sharpe_ratio(observed_sr=0.0, n_obs=252, sharpe_variance=1.0, n_trials=100)
    assert dsr < 0.1
