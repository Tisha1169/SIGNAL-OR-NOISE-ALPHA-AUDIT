import polars as pl
import pytest

from signal_noise.features import orderflow


@pytest.fixture
def trades() -> pl.DataFrame:
    # is_buyer_maker=False -> taker buy (+1); True -> taker sell (-1)
    return pl.DataFrame(
        {
            "price": [100.0, 100.5, 100.2, 100.8, 100.6],
            "quantity": [1.0, 2.0, 1.0, 3.0, 1.0],
            "is_buyer_maker": [False, False, True, False, True],
        }
    )


def test_trade_sign(trades):
    assert orderflow.trade_sign(trades).to_list() == [1, 1, -1, 1, -1]


def test_signed_volume(trades):
    assert orderflow.signed_volume(trades).to_list() == [1.0, 2.0, -1.0, 3.0, -1.0]


def test_rolling_signed_volume_is_trailing(trades):
    result = orderflow.rolling_signed_volume(trades, window=2)
    # row 2: signed volume rows 1,2 = 2.0 + (-1.0) = 1.0
    assert result[2] == pytest.approx(1.0)


def test_rolling_trade_count_imbalance(trades):
    result = orderflow.rolling_trade_count_imbalance(trades, window=3)
    # rows 0,1,2: signs [1,1,-1] -> 2 buys, 1 sell -> (2-1)/3
    assert result[2] == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    "fn",
    [
        orderflow.signed_volume,
        lambda t: orderflow.rolling_signed_volume(t, window=3),
        lambda t: orderflow.rolling_trade_count_imbalance(t, window=3),
    ],
)
def test_no_lookahead_truncation_invariance(trades, fn):
    full = fn(trades)
    for cutoff in range(1, len(trades) + 1):
        truncated = fn(trades[:cutoff])
        for i in range(cutoff):
            full_val, trunc_val = full[i], truncated[i]
            if full_val is None or full_val != full_val:
                assert trunc_val is None or trunc_val != trunc_val
            else:
                assert trunc_val == pytest.approx(full_val)
