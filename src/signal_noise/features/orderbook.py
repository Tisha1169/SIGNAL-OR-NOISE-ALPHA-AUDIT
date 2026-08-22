"""Order-book-derived features computed from a point-in-time LOB snapshot
frame. Every function here is a pure row-wise transform (row t depends only
on row t's own columns), so leakage cannot enter at this layer -- it can
only enter upstream, in how the frame's rows were assembled in event-time
order (see signal_noise.lob.reconstruction).

Expected input columns: `bid_price_1..N`, `bid_qty_1..N`, `ask_price_1..N`,
`ask_qty_1..N`, ordered best-to-worst (level 1 = best bid / best ask).
"""

from __future__ import annotations

import functools
import operator

import polars as pl


def _sum_columns(book: pl.DataFrame, names: list[str]) -> pl.Series:
    return functools.reduce(operator.add, (book[name] for name in names))


def mid_price(book: pl.DataFrame) -> pl.Series:
    return ((book["bid_price_1"] + book["ask_price_1"]) / 2.0).alias("mid_price")


def spread(book: pl.DataFrame) -> pl.Series:
    return (book["ask_price_1"] - book["bid_price_1"]).alias("spread")


def microprice(book: pl.DataFrame) -> pl.Series:
    """Volume-weighted mid price: weights each side's price by the
    *opposite* side's resting quantity, so a thin ask relative to a deep
    bid pulls the microprice toward the ask (more likely to be hit next)."""
    bid_p, ask_p = book["bid_price_1"], book["ask_price_1"]
    bid_q, ask_q = book["bid_qty_1"], book["ask_qty_1"]
    total_q = bid_q + ask_q
    return ((bid_p * ask_q + ask_p * bid_q) / total_q).alias("microprice")


def order_book_imbalance(book: pl.DataFrame, levels: int = 1) -> pl.Series:
    """(bid_depth - ask_depth) / (bid_depth + ask_depth) summed over the
    top `levels` levels. Ranges from -1 (all ask liquidity) to +1 (all bid
    liquidity)."""
    bid_depth = _sum_columns(book, [f"bid_qty_{i}" for i in range(1, levels + 1)])
    ask_depth = _sum_columns(book, [f"ask_qty_{i}" for i in range(1, levels + 1)])
    return ((bid_depth - ask_depth) / (bid_depth + ask_depth)).alias(
        f"order_book_imbalance_{levels}"
    )


def weighted_mid_price(book: pl.DataFrame, levels: int = 5) -> pl.Series:
    """Mid price weighted by depth across the top `levels` on each side,
    a smoother alternative to the level-1-only mid_price above."""
    bid_depth = _sum_columns(book, [f"bid_qty_{i}" for i in range(1, levels + 1)])
    ask_depth = _sum_columns(book, [f"ask_qty_{i}" for i in range(1, levels + 1)])
    bid_notional = functools.reduce(
        operator.add,
        (book[f"bid_price_{i}"] * book[f"bid_qty_{i}"] for i in range(1, levels + 1)),
    )
    ask_notional = functools.reduce(
        operator.add,
        (book[f"ask_price_{i}"] * book[f"ask_qty_{i}"] for i in range(1, levels + 1)),
    )
    bid_vwap = bid_notional / bid_depth
    ask_vwap = ask_notional / ask_depth
    return ((bid_vwap + ask_vwap) / 2.0).alias(f"weighted_mid_price_{levels}")
