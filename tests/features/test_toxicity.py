import polars as pl
import pytest

from signal_noise.features import toxicity


@pytest.fixture
def one_sided_trades() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "price": [100.0] * 5,
            "quantity": [1.0, 1.0, 1.0, 1.0, 1.0],
            "is_buyer_maker": [False, False, False, False, False],
        }
    )


@pytest.fixture
def balanced_trades() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "price": [100.0] * 5,
            "quantity": [1.0, 1.0, 1.0, 1.0, 1.0],
            "is_buyer_maker": [False, True, False, True, False],
        }
    )


def test_one_sided_flow_is_maximally_toxic(one_sided_trades):
    result = toxicity.order_flow_toxicity(one_sided_trades, window=3)
    assert result[4] == pytest.approx(1.0)


def test_balanced_flow_is_low_toxicity(balanced_trades):
    result = toxicity.order_flow_toxicity(balanced_trades, window=4)
    assert result[4] < 1.0


def test_no_lookahead_truncation_invariance(balanced_trades):
    def fn(t):
        return toxicity.order_flow_toxicity(t, window=3)

    full = fn(balanced_trades)
    for cutoff in range(1, len(balanced_trades) + 1):
        truncated = fn(balanced_trades[:cutoff])
        for i in range(cutoff):
            full_val, trunc_val = full[i], truncated[i]
            if full_val is None or full_val != full_val:
                assert trunc_val is None or trunc_val != trunc_val
            else:
                assert trunc_val == pytest.approx(full_val)
