import polars as pl
import pytest

from signal_noise.features import volatility


@pytest.fixture
def price() -> pl.Series:
    return pl.Series("mid", [100.0, 101.0, 99.0, 102.0, 98.0, 103.0])


def test_realized_volatility_nonnegative(price):
    result = volatility.realized_volatility(price, window=3)
    for v in result.drop_nulls().to_list():
        assert v >= 0


def test_realized_range_scales_with_dispersion():
    calm = pl.Series([100.0, 100.1, 100.0, 100.1, 100.0])
    volatile = pl.Series([100.0, 105.0, 95.0, 108.0, 92.0])
    calm_range = volatility.realized_range(calm, window=4)[4]
    volatile_range = volatility.realized_range(volatile, window=4)[4]
    assert volatile_range > calm_range


@pytest.mark.parametrize(
    "fn",
    [
        lambda p: volatility.realized_volatility(p, window=3),
        lambda p: volatility.realized_range(p, window=3),
    ],
)
def test_no_lookahead_truncation_invariance(price, fn):
    full = fn(price)
    for cutoff in range(1, len(price) + 1):
        truncated = fn(price[:cutoff])
        for i in range(cutoff):
            full_val, trunc_val = full[i], truncated[i]
            if full_val is None or full_val != full_val:
                assert trunc_val is None or trunc_val != trunc_val
            else:
                assert trunc_val == pytest.approx(full_val)
