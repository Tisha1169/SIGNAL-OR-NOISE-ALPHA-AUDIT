import pytest
from pydantic import ValidationError

from signal_noise.data.schema import DataQualityReport, DepthDiff, DepthSnapshot, Trade


def test_depth_snapshot_valid():
    snap = DepthSnapshot(
        symbol="BTCUSDT",
        last_update_id=123,
        bids=[(50000.0, 1.5), (49999.5, 2.0)],
        asks=[(50000.5, 1.0)],
        captured_at_ms=1_700_000_000_000,
    )
    assert snap.symbol == "BTCUSDT"
    assert len(snap.bids) == 2


def test_depth_snapshot_rejects_negative_price():
    with pytest.raises(ValidationError):
        DepthSnapshot(
            symbol="BTCUSDT",
            last_update_id=1,
            bids=[(-1.0, 1.0)],
            asks=[],
            captured_at_ms=1,
        )


def test_depth_diff_valid():
    diff = DepthDiff(
        symbol="BTCUSDT",
        event_time_ms=1_700_000_000_000,
        first_update_id=100,
        final_update_id=105,
        bids=[(50000.0, 0.0)],
        asks=[],
        captured_at_ms=1_700_000_000_010,
    )
    assert diff.final_update_id > diff.first_update_id


def test_trade_valid():
    trade = Trade(
        symbol="BTCUSDT",
        trade_id=42,
        price=50000.0,
        quantity=0.01,
        trade_time_ms=1_700_000_000_000,
        is_buyer_maker=True,
        captured_at_ms=1_700_000_000_005,
    )
    assert trade.is_buyer_maker is True


def test_data_quality_report_is_clean():
    report = DataQualityReport(
        symbol="BTCUSDT",
        start_ms=0,
        end_ms=30_000,
        n_snapshots=1,
        n_diffs=10,
        n_trades=5,
        n_sequence_gaps=0,
        n_duplicate_events=0,
        n_timestamp_violations=0,
        max_clock_skew_ms=50,
    )
    assert report.is_clean
    assert report.duration_seconds == 30.0


def test_data_quality_report_not_clean_with_gaps():
    report = DataQualityReport(
        symbol="BTCUSDT",
        start_ms=0,
        end_ms=30_000,
        n_snapshots=1,
        n_diffs=10,
        n_trades=5,
        n_sequence_gaps=1,
        n_duplicate_events=0,
        n_timestamp_violations=0,
        max_clock_skew_ms=50,
    )
    assert not report.is_clean
