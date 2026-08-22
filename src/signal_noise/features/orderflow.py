"""Order-flow features computed from a trade tape. Expected input columns:
`price`, `quantity`, `is_buyer_maker` (Binance convention: True means the
buyer was the resting maker, i.e. the trade was seller/taker-initiated --
a "sell"; False means the trade was buyer/taker-initiated -- a "buy").

Rolling aggregates use signal_noise.features.temporal's trailing-window
primitives, so every value here depends only on the current trade and
trades strictly before it.
"""

from __future__ import annotations

import polars as pl

from signal_noise.features import temporal


def trade_sign(trades: pl.DataFrame) -> pl.Series:
    """+1 for a taker-buy-initiated trade, -1 for a taker-sell-initiated trade."""
    is_maker = trades["is_buyer_maker"].cast(pl.Int64)  # 1 if seller-initiated, else 0
    return (1 - 2 * is_maker).alias("trade_sign")


def signed_volume(trades: pl.DataFrame) -> pl.Series:
    return (trade_sign(trades) * trades["quantity"]).alias("signed_volume")


def rolling_signed_volume(trades: pl.DataFrame, window: int) -> pl.Series:
    """Trailing sum of signed volume over the last `window` trades -- a
    simple order-flow-imbalance proxy: positive means recent trading was
    buy-dominated."""
    return temporal.rolling_sum(signed_volume(trades), window).alias(
        f"rolling_signed_volume_{window}"
    )


def rolling_trade_count_imbalance(trades: pl.DataFrame, window: int) -> pl.Series:
    """Trailing (buy_count - sell_count) / (buy_count + sell_count) over
    the last `window` trades."""
    sign = trade_sign(trades)
    is_buy = (sign > 0).cast(pl.Float64)
    is_sell = (sign < 0).cast(pl.Float64)
    buy_count = temporal.rolling_sum(is_buy, window)
    sell_count = temporal.rolling_sum(is_sell, window)
    return ((buy_count - sell_count) / (buy_count + sell_count)).alias(
        f"rolling_trade_count_imbalance_{window}"
    )
