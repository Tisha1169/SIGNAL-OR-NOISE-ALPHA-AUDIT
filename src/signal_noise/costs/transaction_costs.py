"""Transaction cost model: exchange fees, bid-ask spread crossing, and a
fixed slippage buffer, combined into a round-trip cost (in basis points of
notional) that can be subtracted from a trade's gross return.

Spread cost is computed from the *realized* quoted spread observed in the
captured data at entry/exit, per configs/costs.yaml's
`spread_model.source: realized_quoted_spread` -- not a fixed assumption.
"""

from __future__ import annotations


def spread_cost_bps(price: float, spread: float) -> float:
    """Cost (in bps of `price`) of crossing half the quoted `spread` to
    execute -- the standard assumption that a marketable order pays half
    the spread relative to the mid price."""
    if price <= 0:
        raise ValueError(f"price must be positive, got {price}")
    if spread < 0:
        raise ValueError(f"spread must be >= 0, got {spread}")
    return (spread / 2.0) / price * 10_000


def round_trip_cost_bps(
    entry_price: float,
    exit_price: float,
    entry_spread: float,
    exit_spread: float,
    fee_bps: float,
    slippage_bps: float = 0.0,
) -> float:
    """Total round-trip cost in bps: (fee + slippage + half-spread) paid on
    entry, plus the same on exit."""
    entry_cost = fee_bps + slippage_bps + spread_cost_bps(entry_price, entry_spread)
    exit_cost = fee_bps + slippage_bps + spread_cost_bps(exit_price, exit_spread)
    return entry_cost + exit_cost


def net_return_pct(gross_return_pct: float, round_trip_cost_bps_value: float) -> float:
    """Subtract round-trip transaction costs (bps) from a gross trade return
    (fraction, e.g. 0.001 = 10bps) to get the realistic net return."""
    return gross_return_pct - round_trip_cost_bps_value / 10_000
