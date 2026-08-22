"""Liquidity features: how much size is resting near the top of book, and
how it's distributed between bid and ask sides. Row-wise transforms over
the same LOB snapshot frame as signal_noise.features.orderbook.
"""

from __future__ import annotations

import functools
import operator

import polars as pl


def total_depth(book: pl.DataFrame, side: str, levels: int = 5) -> pl.Series:
    if side not in ("bid", "ask"):
        raise ValueError(f"side must be 'bid' or 'ask', got {side!r}")
    return functools.reduce(
        operator.add, (book[f"{side}_qty_{i}"] for i in range(1, levels + 1))
    ).alias(f"total_depth_{side}_{levels}")


def quoted_depth_value(book: pl.DataFrame, side: str, levels: int = 5) -> pl.Series:
    """Total resting notional (price * qty) near the top of book, in quote
    currency -- a proxy for how much capital would need to move the book."""
    if side not in ("bid", "ask"):
        raise ValueError(f"side must be 'bid' or 'ask', got {side!r}")
    return functools.reduce(
        operator.add,
        (book[f"{side}_price_{i}"] * book[f"{side}_qty_{i}"] for i in range(1, levels + 1)),
    ).alias(f"quoted_depth_value_{side}_{levels}")


def depth_ratio(book: pl.DataFrame, levels: int = 5) -> pl.Series:
    """Bid depth as a fraction of total depth near the top of book. 0.5
    means balanced liquidity; >0.5 means bid-heavy."""
    bid = total_depth(book, "bid", levels)
    ask = total_depth(book, "ask", levels)
    return (bid / (bid + ask)).alias(f"depth_ratio_{levels}")
