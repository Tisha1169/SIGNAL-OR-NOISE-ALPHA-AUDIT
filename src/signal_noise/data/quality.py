"""Data quality validation: sequence-gap detection, duplicate detection,
timestamp monotonicity, and clock-skew checks over captured depth diffs
and trades.
"""

from __future__ import annotations

from signal_noise.data.schema import DataQualityReport, DepthDiff, Trade


def find_sequence_gaps(diffs: list[DepthDiff]) -> list[dict]:
    """Binance guarantees each diff's `first_update_id` is exactly one more
    than the previous diff's `final_update_id`. A gap means at least one
    update was missed (dropped connection, backpressure, etc.)."""
    gaps: list[dict] = []
    ordered = sorted(diffs, key=lambda d: d.first_update_id)
    for prev, curr in zip(ordered, ordered[1:], strict=False):
        expected_next = prev.final_update_id + 1
        if curr.first_update_id > expected_next:
            gaps.append(
                {
                    "after_update_id": prev.final_update_id,
                    "expected_first_update_id": expected_next,
                    "actual_first_update_id": curr.first_update_id,
                    "missed_updates": curr.first_update_id - expected_next,
                }
            )
    return gaps


def find_duplicate_diffs(diffs: list[DepthDiff]) -> int:
    seen: set[tuple[int, int]] = set()
    duplicates = 0
    for d in diffs:
        key = (d.first_update_id, d.final_update_id)
        if key in seen:
            duplicates += 1
        else:
            seen.add(key)
    return duplicates


def find_duplicate_trades(trades: list[Trade]) -> int:
    seen: set[int] = set()
    duplicates = 0
    for t in trades:
        if t.trade_id in seen:
            duplicates += 1
        else:
            seen.add(t.trade_id)
    return duplicates


def find_timestamp_violations(events: list[DepthDiff] | list[Trade], time_field: str) -> int:
    """Count out-of-order events by capture-side receipt time. Exchange-side
    event/trade time is not required to be monotonic across events with
    identical timestamps, but capture-side receipt order must be non-decreasing
    since it reflects our own single-threaded reader loop."""
    violations = 0
    prev_captured_at = None
    for e in events:
        if prev_captured_at is not None and e.captured_at_ms < prev_captured_at:
            violations += 1
        prev_captured_at = e.captured_at_ms
    return violations


def max_clock_skew_ms(events: list[DepthDiff] | list[Trade], exchange_time_field: str) -> int:
    """Max |captured_at_ms - exchange_timestamp_ms| observed, a proxy for
    network + processing latency between the exchange and this capture host."""
    if not events:
        return 0
    skews = [
        abs(e.captured_at_ms - getattr(e, exchange_time_field)) for e in events
    ]
    return max(skews)


def build_quality_report(
    symbol: str,
    diffs: list[DepthDiff],
    trades: list[Trade],
    n_snapshots: int,
) -> DataQualityReport:
    all_timestamps = [d.captured_at_ms for d in diffs] + [t.captured_at_ms for t in trades]
    start_ms = min(all_timestamps) if all_timestamps else 0
    end_ms = max(all_timestamps) if all_timestamps else 0

    gaps = find_sequence_gaps(diffs)
    dup_diffs = find_duplicate_diffs(diffs)
    dup_trades = find_duplicate_trades(trades)
    ts_violations_diffs = find_timestamp_violations(diffs, "event_time_ms")
    ts_violations_trades = find_timestamp_violations(trades, "trade_time_ms")

    skew_diffs = max_clock_skew_ms(diffs, "event_time_ms")
    skew_trades = max_clock_skew_ms(trades, "trade_time_ms")

    return DataQualityReport(
        symbol=symbol,
        start_ms=start_ms,
        end_ms=end_ms,
        n_snapshots=n_snapshots,
        n_diffs=len(diffs),
        n_trades=len(trades),
        n_sequence_gaps=len(gaps),
        n_duplicate_events=dup_diffs + dup_trades,
        n_timestamp_violations=ts_violations_diffs + ts_violations_trades,
        max_clock_skew_ms=max(skew_diffs, skew_trades),
        gap_details=gaps,
    )
