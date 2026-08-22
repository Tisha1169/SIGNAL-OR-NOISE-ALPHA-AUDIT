"""Event-aware backtest engine: explicit signal timestamp, decision
timestamp, and execution timestamp, with fills resolved against the actual
next available price tick at-or-after the required time (never a price
that existed before it was achievable). This is deliberately not a
vectorized "apply returns to positions" backtester -- that style hides
exactly the look-ahead bugs this project exists to catch.
"""

from __future__ import annotations

import bisect
from dataclasses import dataclass


@dataclass(frozen=True)
class Trade:
    signal_time_ms: int
    execution_time_ms: int
    exit_time_ms: int
    entry_price: float
    exit_price: float
    position: int  # -1 (short), 0 (flat), +1 (long)
    return_pct: float
    turnover: float  # |position - previous_position|


def _price_at_or_after(
    price_times_ms: list[int], price_values: list[float], target_ms: int
) -> tuple[int, float] | None:
    """The first (time, price) pair with time >= target_ms, or None if the
    target is after every observed price -- i.e. the fill is not yet
    achievable given the data on hand."""
    idx = bisect.bisect_left(price_times_ms, target_ms)
    if idx >= len(price_times_ms):
        return None
    return price_times_ms[idx], price_values[idx]


def run_event_aware_backtest(
    signal_times_ms: list[int],
    signal_values: list[float],
    price_times_ms: list[int],
    price_values: list[float],
    *,
    holding_horizon_seconds: float,
    decision_to_execution_latency_ms: float,
    threshold: float = 0.0,
) -> list[Trade]:
    """For each signal observation, take a position (+1/-1 if the signal
    exceeds `threshold` in either direction, else flat) and resolve entry
    and exit fills at `decision_to_execution_latency_ms` and
    `holding_horizon_seconds` later respectively, using the first price
    tick at or after each required time. Flat signals are skipped (no
    trade, but they do reset the position used for the next turnover
    calculation).

    `price_times_ms` must be sorted ascending; this is the caller's
    responsibility (LOB replay / trade-tape output is already time-ordered).
    """
    if len(signal_times_ms) != len(signal_values):
        raise ValueError("signal_times_ms and signal_values must be the same length")
    if len(price_times_ms) != len(price_values):
        raise ValueError("price_times_ms and price_values must be the same length")

    trades: list[Trade] = []
    prev_position = 0

    for signal_time_ms, value in zip(signal_times_ms, signal_values, strict=True):
        if value > threshold:
            position = 1
        elif value < -threshold:
            position = -1
        else:
            prev_position = 0
            continue

        execution_time_ms = round(signal_time_ms + decision_to_execution_latency_ms)
        entry = _price_at_or_after(price_times_ms, price_values, execution_time_ms)
        if entry is None:
            continue
        _, entry_price = entry

        exit_target_ms = round(execution_time_ms + holding_horizon_seconds * 1000)
        exit_fill = _price_at_or_after(price_times_ms, price_values, exit_target_ms)
        if exit_fill is None:
            continue
        exit_time_ms, exit_price = exit_fill

        return_pct = position * (exit_price - entry_price) / entry_price
        turnover = abs(position - prev_position)

        trades.append(
            Trade(
                signal_time_ms=signal_time_ms,
                execution_time_ms=execution_time_ms,
                exit_time_ms=exit_time_ms,
                entry_price=entry_price,
                exit_price=exit_price,
                position=position,
                return_pct=return_pct,
                turnover=turnover,
            )
        )
        prev_position = position

    return trades
