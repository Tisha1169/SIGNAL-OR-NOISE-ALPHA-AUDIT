"""Order-flow toxicity proxies. This is deliberately a simplified proxy, not
a full VPIN (volume-synchronized probability of informed trading)
implementation -- VPIN requires volume-bucketed (not trade-count-windowed)
aggregation and bulk volume classification, which is out of scope until a
concrete signal candidate motivates the added complexity. Documented here so
the simplification is explicit rather than silently assumed.

Built on signal_noise.features.temporal's trailing-window primitives, so
values are causal by construction.
"""

from __future__ import annotations

import polars as pl

from signal_noise.features import orderflow, temporal


def order_flow_toxicity(trades: pl.DataFrame, window: int) -> pl.Series:
    """Trailing |net signed volume| / total volume over the last `window`
    trades. Near 1.0 means recent flow was one-sided (informed-trading-like);
    near 0.0 means recent flow was balanced (noise-trading-like)."""
    signed = orderflow.signed_volume(trades)
    total = trades["quantity"]
    rolling_net_signed = temporal.rolling_sum(signed, window)
    rolling_total = temporal.rolling_sum(total, window)
    return (rolling_net_signed.abs() / rolling_total).alias(f"order_flow_toxicity_{window}")
