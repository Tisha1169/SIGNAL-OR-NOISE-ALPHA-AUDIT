import polars as pl
import pytest

from signal_noise.features import temporal


@pytest.fixture
def series() -> pl.Series:
    return pl.Series("x", [1.0, 2.0, 4.0, 8.0, 16.0, 32.0])


def test_lag_shifts_by_k(series):
    result = temporal.lag(series, k=1)
    assert result.to_list() == [None, 1.0, 2.0, 4.0, 8.0, 16.0]


def test_lag_rejects_nonpositive_k(series):
    with pytest.raises(ValueError):
        temporal.lag(series, k=0)
    with pytest.raises(ValueError):
        temporal.lag(series, k=-1)


def test_rolling_mean_is_trailing(series):
    result = temporal.rolling_mean(series, window=2)
    # row 2 (value 4.0) should average rows 1,2 (2.0, 4.0) = 3.0, not include row 3
    assert result[2] == pytest.approx(3.0)


def test_rolling_sum_and_std(series):
    s = temporal.rolling_sum(series, window=2)
    assert s[1] == pytest.approx(3.0)  # 1.0 + 2.0
    std = temporal.rolling_std(series, window=3)
    assert std[5] is not None


def test_diff_is_causal_first_difference(series):
    result = temporal.diff(series, k=1)
    assert result.to_list() == [None, 1.0, 2.0, 4.0, 8.0, 16.0]


def test_log_returns(series):
    result = temporal.log_returns(series, k=1)
    assert result[1] == pytest.approx(0.6931471805599453)  # log(2/1)


@pytest.mark.parametrize(
    "fn",
    [
        lambda s: temporal.lag(s, 2),
        lambda s: temporal.rolling_mean(s, 3),
        lambda s: temporal.rolling_std(s, 3),
        lambda s: temporal.rolling_sum(s, 3),
        lambda s: temporal.diff(s, 1),
        lambda s: temporal.log_returns(s, 1),
    ],
)
def test_no_lookahead_truncation_invariance(series, fn):
    """The defining leakage test: every value computed on the full series
    must equal the value computed on a truncated prefix, for every index
    within that prefix. If a transform used any future row, truncating the
    series would change an earlier value."""
    full = fn(series)
    for cutoff in range(1, len(series) + 1):
        truncated = fn(series[:cutoff])
        for i in range(cutoff):
            full_val = full[i]
            trunc_val = truncated[i]
            if full_val is None or (isinstance(full_val, float) and full_val != full_val):
                assert trunc_val is None or trunc_val != trunc_val
            else:
                assert trunc_val == pytest.approx(full_val)
