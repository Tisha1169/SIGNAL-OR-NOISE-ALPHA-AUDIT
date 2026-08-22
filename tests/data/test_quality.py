from signal_noise.data.quality import (
    build_quality_report,
    find_duplicate_diffs,
    find_duplicate_trades,
    find_sequence_gaps,
    find_timestamp_violations,
    max_clock_skew_ms,
)
from signal_noise.data.schema import DepthDiff, Trade


def _diff(
    first_id: int, final_id: int, captured_at_ms: int = 0, event_time_ms: int = 0
) -> DepthDiff:
    return DepthDiff(
        symbol="BTCUSDT",
        event_time_ms=event_time_ms or captured_at_ms,
        first_update_id=first_id,
        final_update_id=final_id,
        bids=[],
        asks=[],
        captured_at_ms=captured_at_ms,
    )


def _trade(trade_id: int, captured_at_ms: int = 0, trade_time_ms: int = 0) -> Trade:
    return Trade(
        symbol="BTCUSDT",
        trade_id=trade_id,
        price=100.0,
        quantity=1.0,
        trade_time_ms=trade_time_ms or captured_at_ms,
        is_buyer_maker=False,
        captured_at_ms=captured_at_ms,
    )


def test_no_gaps_when_contiguous():
    diffs = [_diff(1, 5), _diff(6, 10), _diff(11, 15)]
    assert find_sequence_gaps(diffs) == []


def test_detects_single_gap():
    diffs = [_diff(1, 5), _diff(10, 15)]
    gaps = find_sequence_gaps(diffs)
    assert len(gaps) == 1
    assert gaps[0]["missed_updates"] == 4


def test_detects_multiple_gaps():
    diffs = [_diff(1, 5), _diff(10, 15), _diff(20, 25)]
    gaps = find_sequence_gaps(diffs)
    assert len(gaps) == 2


def test_duplicate_diffs_detected():
    diffs = [_diff(1, 5), _diff(1, 5), _diff(6, 10)]
    assert find_duplicate_diffs(diffs) == 1


def test_duplicate_trades_detected():
    trades = [_trade(1), _trade(2), _trade(1)]
    assert find_duplicate_trades(trades) == 1


def test_timestamp_monotonicity_violation():
    diffs = [_diff(1, 5, captured_at_ms=100), _diff(6, 10, captured_at_ms=50)]
    assert find_timestamp_violations(diffs, "event_time_ms") == 1


def test_timestamp_monotonicity_clean():
    diffs = [_diff(1, 5, captured_at_ms=100), _diff(6, 10, captured_at_ms=200)]
    assert find_timestamp_violations(diffs, "event_time_ms") == 0


def test_clock_skew_computed():
    diffs = [_diff(1, 5, captured_at_ms=1050, event_time_ms=1000)]
    assert max_clock_skew_ms(diffs, "event_time_ms") == 50


def test_build_quality_report_clean_synthetic_session():
    diffs = [_diff(1, 5, captured_at_ms=1000, event_time_ms=1000),
              _diff(6, 10, captured_at_ms=2000, event_time_ms=2000)]
    trades = [_trade(1, captured_at_ms=1500, trade_time_ms=1500)]
    report = build_quality_report("BTCUSDT", diffs, trades, n_snapshots=1)
    assert report.is_clean
    assert report.n_diffs == 2
    assert report.n_trades == 1
    assert report.n_sequence_gaps == 0


def test_build_quality_report_flags_gap():
    diffs = [_diff(1, 5, captured_at_ms=1000, event_time_ms=1000),
              _diff(10, 15, captured_at_ms=2000, event_time_ms=2000)]
    report = build_quality_report("BTCUSDT", diffs, [], n_snapshots=1)
    assert not report.is_clean
    assert report.n_sequence_gaps == 1
    assert len(report.gap_details) == 1
