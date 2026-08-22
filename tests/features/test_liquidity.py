import polars as pl
import pytest

from signal_noise.features import liquidity


@pytest.fixture
def book() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "bid_price_1": [100.0, 99.0],
            "bid_qty_1": [1.0, 2.0],
            "bid_price_2": [99.5, 98.5],
            "bid_qty_2": [2.0, 1.0],
            "ask_price_1": [101.0, 100.0],
            "ask_qty_1": [1.0, 4.0],
            "ask_price_2": [101.5, 100.5],
            "ask_qty_2": [2.0, 1.0],
        }
    )


def test_total_depth(book):
    assert liquidity.total_depth(book, "bid", levels=2).to_list() == [3.0, 3.0]
    assert liquidity.total_depth(book, "ask", levels=2).to_list() == [3.0, 5.0]


def test_total_depth_rejects_bad_side(book):
    with pytest.raises(ValueError):
        liquidity.total_depth(book, "mid", levels=1)


def test_quoted_depth_value(book):
    result = liquidity.quoted_depth_value(book, "bid", levels=1)
    assert result.to_list() == [100.0, 198.0]


def test_depth_ratio_balanced_vs_skewed(book):
    result = liquidity.depth_ratio(book, levels=2)
    assert result[0] == pytest.approx(0.5)  # 3 vs 3
    assert result[1] < 0.5  # bid 3 vs ask 5 -> ask heavier


@pytest.mark.parametrize(
    "fn",
    [
        lambda b: liquidity.total_depth(b, "bid", levels=2),
        lambda b: liquidity.quoted_depth_value(b, "ask", levels=1),
        lambda b: liquidity.depth_ratio(b, levels=2),
    ],
)
def test_row_wise_no_lookahead(book, fn):
    full = fn(book)
    for cutoff in range(1, len(book) + 1):
        truncated = fn(book[:cutoff])
        for i in range(cutoff):
            assert truncated[i] == pytest.approx(full[i])
