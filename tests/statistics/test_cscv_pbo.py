import numpy as np
import pytest

from signal_noise.statistics.cscv_pbo import (
    PBOResult,
    probability_of_backtest_overfitting,
)


def test_pbo_high_for_pure_noise_strategies():
    """N strategies with no true skill differences (all iid noise): being
    the in-sample winner should carry no out-of-sample predictive power,
    so PBO should sit near 0.5."""
    rng = np.random.default_rng(7)
    returns = rng.normal(0, 1, size=(160, 20))  # T=160, N=20
    result = probability_of_backtest_overfitting(returns, n_blocks=16)
    assert 0.3 < result.pbo < 0.7


def test_pbo_low_when_one_strategy_has_true_persistent_skill():
    """One strategy has a large, consistent positive mean baked into every
    block; the rest are noise. It should dominate both IS and OOS
    selection almost every time, so PBO should be low."""
    rng = np.random.default_rng(11)
    n_periods, n_strategies = 160, 10
    returns = rng.normal(0, 1, size=(n_periods, n_strategies))
    returns[:, 0] = rng.normal(2.0, 1, size=n_periods)  # strategy 0: real skill
    result = probability_of_backtest_overfitting(returns, n_blocks=16)
    assert result.pbo < 0.2


def test_pbo_is_a_valid_probability():
    rng = np.random.default_rng(3)
    returns = rng.normal(0, 1, size=(48, 8))
    result = probability_of_backtest_overfitting(returns, n_blocks=8)
    assert 0.0 <= result.pbo <= 1.0
    assert isinstance(result, PBOResult)


def test_number_of_combinations_matches_binomial_coefficient():
    from math import comb

    rng = np.random.default_rng(1)
    returns = rng.normal(0, 1, size=(48, 6))
    result = probability_of_backtest_overfitting(returns, n_blocks=8)
    assert result.n_combinations == comb(8, 4)


def test_rejects_odd_n_blocks():
    returns = np.zeros((100, 5))
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(returns, n_blocks=15)


def test_rejects_indivisible_period_count():
    returns = np.zeros((100, 5))
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(returns, n_blocks=7)  # even required anyway
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(returns, n_blocks=12)  # 100 % 12 != 0


def test_rejects_single_strategy():
    returns = np.zeros((100, 1))
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(returns, n_blocks=10)


def test_rejects_non_2d_input():
    with pytest.raises(ValueError):
        probability_of_backtest_overfitting(np.zeros(100), n_blocks=10)


def test_logits_list_length_matches_n_combinations():
    rng = np.random.default_rng(5)
    returns = rng.normal(0, 1, size=(48, 6))
    result = probability_of_backtest_overfitting(returns, n_blocks=8)
    assert len(result.logits) == result.n_combinations
