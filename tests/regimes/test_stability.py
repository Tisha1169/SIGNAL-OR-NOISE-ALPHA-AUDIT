import pytest

from signal_noise.regimes.stability import (
    RegimeStats,
    classify_liquidity_bucket,
    classify_volatility_bucket,
    is_stable_across_regimes,
    regime_conditional_stats,
    tag_regimes,
)


def test_volatility_bucket_boundaries():
    assert classify_volatility_bucket(0.0, low_max=0.3, medium_max=0.6) == "low"
    assert classify_volatility_bucket(0.3, low_max=0.3, medium_max=0.6) == "low"  # inclusive
    assert classify_volatility_bucket(0.31, low_max=0.3, medium_max=0.6) == "medium"
    assert classify_volatility_bucket(0.6, low_max=0.3, medium_max=0.6) == "medium"
    assert classify_volatility_bucket(0.61, low_max=0.3, medium_max=0.6) == "high"


def test_volatility_rejects_negative():
    with pytest.raises(ValueError):
        classify_volatility_bucket(-0.1, low_max=0.3, medium_max=0.6)


def test_liquidity_bucket_boundaries():
    assert classify_liquidity_bucket(10_000, thin_max=50_000, medium_max=250_000) == "thin"
    assert classify_liquidity_bucket(50_000, thin_max=50_000, medium_max=250_000) == "thin"
    assert classify_liquidity_bucket(50_001, thin_max=50_000, medium_max=250_000) == "medium"
    assert classify_liquidity_bucket(250_000, thin_max=50_000, medium_max=250_000) == "medium"
    assert classify_liquidity_bucket(250_001, thin_max=50_000, medium_max=250_000) == "deep"


def test_tag_regimes_combines_both_buckets():
    labels = tag_regimes(
        volatility=[0.1, 0.9],
        liquidity_depth=[10_000, 300_000],
        vol_low_max=0.3,
        vol_medium_max=0.6,
        liq_thin_max=50_000,
        liq_medium_max=250_000,
    )
    assert labels == ["low_thin", "high_deep"]


def test_tag_regimes_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        tag_regimes(
            volatility=[0.1, 0.2],
            liquidity_depth=[10_000],
            vol_low_max=0.3,
            vol_medium_max=0.6,
            liq_thin_max=50_000,
            liq_medium_max=250_000,
        )


def test_regime_conditional_stats_basic():
    returns = [0.01, 0.02, 0.03, -0.01, -0.02]
    labels = ["A", "A", "A", "B", "B"]
    stats = regime_conditional_stats(returns, labels)
    by_regime = {s.regime: s for s in stats}
    assert by_regime["A"].n == 3
    assert by_regime["A"].mean_return == pytest.approx(0.02)
    assert by_regime["A"].sharpe is not None
    assert by_regime["B"].n == 2
    assert by_regime["B"].mean_return == pytest.approx(-0.015)


def test_regime_with_single_observation_has_no_sharpe():
    stats = regime_conditional_stats([0.05], ["only_one"])
    assert stats[0].n == 1
    assert stats[0].std_return is None
    assert stats[0].sharpe is None


def test_regime_with_zero_variance_has_no_sharpe():
    stats = regime_conditional_stats([0.01, 0.01, 0.01], ["flat", "flat", "flat"])
    assert stats[0].std_return == 0.0
    assert stats[0].sharpe is None


def test_regime_stats_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        regime_conditional_stats([0.01, 0.02], ["A"])


def test_is_stable_across_regimes_true_when_all_nonnegative():
    stats = [
        RegimeStats("A", 20, 0.01, 0.02, 0.5),
        RegimeStats("B", 15, 0.005, 0.02, 0.25),
    ]
    assert is_stable_across_regimes(stats, min_observations_per_regime=10)


def test_is_stable_across_regimes_false_when_one_regime_negative():
    stats = [
        RegimeStats("A", 20, 0.01, 0.02, 0.5),
        RegimeStats("B", 15, -0.02, 0.02, -1.0),
    ]
    assert not is_stable_across_regimes(stats, min_observations_per_regime=10)


def test_is_stable_ignores_low_sample_regimes():
    """A negative-return regime with too few observations to trust
    shouldn't by itself be treated as instability."""
    stats = [
        RegimeStats("A", 20, 0.01, 0.02, 0.5),
        RegimeStats("B", 3, -0.5, 0.1, -5.0),  # n=3, below threshold
    ]
    assert is_stable_across_regimes(stats, min_observations_per_regime=10)


def test_is_stable_false_when_no_regime_meets_minimum():
    stats = [RegimeStats("A", 3, 0.01, 0.02, 0.5)]
    assert not is_stable_across_regimes(stats, min_observations_per_regime=10)
