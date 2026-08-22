import polars as pl
import pytest

from signal_noise.features import orderbook


@pytest.fixture
def book() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "bid_price_1": [100.0, 100.0, 99.0],
            "bid_qty_1": [1.0, 3.0, 2.0],
            "bid_price_2": [99.5, 99.5, 98.5],
            "bid_qty_2": [2.0, 2.0, 1.0],
            "ask_price_1": [101.0, 100.5, 100.0],
            "ask_qty_1": [1.0, 1.0, 4.0],
            "ask_price_2": [101.5, 101.0, 100.5],
            "ask_qty_2": [2.0, 3.0, 1.0],
        }
    )


def test_mid_price(book):
    result = orderbook.mid_price(book)
    assert result.to_list() == [100.5, 100.25, 99.5]


def test_spread(book):
    result = orderbook.spread(book)
    assert result.to_list() == [1.0, 0.5, 1.0]


def test_microprice_weighted_by_opposite_side_depth(book):
    result = orderbook.microprice(book)
    # row 0: bid_qty=1, ask_qty=1 -> exactly midpoint
    assert result[0] == pytest.approx(100.5)
    # row 1: bid_price=100.0/qty=3.0, ask_price=100.5/qty=1.0. Deep bid interest
    # weights the ask price term more heavily, pulling microprice UP above the
    # simple mid (100.25) -- heavier buy-side depth biases price toward the ask.
    assert result[1] > 100.25


def test_order_book_imbalance_range(book):
    result = orderbook.order_book_imbalance(book, levels=1)
    assert result[0] == pytest.approx(0.0)  # 1 vs 1 -> balanced
    assert -1.0 <= result[1] <= 1.0
    assert result[2] < 0  # ask-heavy row (4.0 ask vs 2.0 bid at level 1)


def test_order_book_imbalance_two_levels(book):
    result = orderbook.order_book_imbalance(book, levels=2)
    assert len(result) == 3


def test_weighted_mid_price(book):
    result = orderbook.weighted_mid_price(book, levels=2)
    assert result.null_count() == 0
    assert all(90 < v < 110 for v in result.to_list())


@pytest.mark.parametrize(
    "fn",
    [
        orderbook.mid_price,
        orderbook.spread,
        orderbook.microprice,
        lambda b: orderbook.order_book_imbalance(b, levels=2),
        lambda b: orderbook.weighted_mid_price(b, levels=2),
    ],
)
def test_row_wise_no_lookahead(book, fn):
    """Order-book features are row-wise: truncating the frame must not
    change any already-computed value, since no row depends on a later one."""
    full = fn(book)
    for cutoff in range(1, len(book) + 1):
        truncated = fn(book[:cutoff])
        for i in range(cutoff):
            assert truncated[i] == pytest.approx(full[i])
