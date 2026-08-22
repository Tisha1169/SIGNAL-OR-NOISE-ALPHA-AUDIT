"""Tests for the non-network, pure-logic pieces of binance_capture.py:
message parsing, URL construction, and Parquet partition writing. These
run with zero network access -- the async fetch_snapshot()/capture()
functions that actually talk to Binance are exercised only by manually
running `python -m signal_noise.data.binance_capture`, never by this
suite, so CI never depends on live network access or external services.
"""

import datetime as dt
import json
import time

import pyarrow.parquet as pq
import pytest

from signal_noise.config import get_data_config
from signal_noise.data.binance_capture import (
    _now_ms,
    _parse_message,
    _raw_partition_dir,
    _stream_url,
    _write_raw_parquet,
)
from signal_noise.data.schema import DepthDiff, Trade


@pytest.fixture(autouse=True)
def _isolated_storage_root(tmp_path, monkeypatch):
    cfg = get_data_config()
    monkeypatch.setattr(cfg, "storage_root", str(tmp_path))
    yield tmp_path


def test_now_ms_is_a_plausible_epoch_millisecond():
    before = int(time.time() * 1000)
    value = _now_ms()
    after = int(time.time() * 1000)
    assert before <= value <= after


def test_stream_url_lowercases_symbol_and_includes_both_streams():
    url = _stream_url("BTCUSDT")
    assert "btcusdt@depth@" in url
    assert "btcusdt@trade" in url
    assert url.startswith(get_data_config().ws_base_url)


def test_parse_message_depth_update_combined_stream_format():
    """Binance's combined-stream WebSocket wraps each event as
    {"stream": "...", "data": {...}} -- the real format actually received
    when subscribing to multiple streams over one connection."""
    raw = json.dumps(
        {
            "stream": "btcusdt@depth@100ms",
            "data": {
                "e": "depthUpdate",
                "E": 1_700_000_000_000,
                "s": "BTCUSDT",
                "U": 100,
                "u": 105,
                "b": [["50000.00", "1.5"]],
                "a": [["50001.00", "2.0"]],
            },
        }
    )
    parsed = _parse_message(raw)
    assert isinstance(parsed, DepthDiff)
    assert parsed.symbol == "BTCUSDT"
    assert parsed.first_update_id == 100
    assert parsed.final_update_id == 105
    assert parsed.bids == [(50000.00, 1.5)]
    assert parsed.asks == [(50001.00, 2.0)]


def test_parse_message_depth_update_raw_single_stream_format():
    """A raw (non-wrapped) event, as would arrive over a single-stream
    connection -- the parser must handle both shapes."""
    raw = json.dumps(
        {
            "e": "depthUpdate",
            "E": 1_700_000_000_000,
            "s": "ETHUSDT",
            "U": 1,
            "u": 2,
            "b": [],
            "a": [],
        }
    )
    parsed = _parse_message(raw)
    assert isinstance(parsed, DepthDiff)
    assert parsed.symbol == "ETHUSDT"


def test_parse_message_trade():
    raw = json.dumps(
        {
            "stream": "btcusdt@trade",
            "data": {
                "e": "trade",
                "s": "BTCUSDT",
                "t": 12345,
                "p": "50000.50",
                "q": "0.01",
                "T": 1_700_000_000_123,
                "m": True,
            },
        }
    )
    parsed = _parse_message(raw)
    assert isinstance(parsed, Trade)
    assert parsed.trade_id == 12345
    assert parsed.price == 50000.50
    assert parsed.quantity == 0.01
    assert parsed.is_buyer_maker is True


def test_parse_message_unknown_event_type_returns_none():
    raw = json.dumps({"data": {"e": "someFutureEventType"}})
    assert _parse_message(raw) is None


def test_parse_message_depth_update_missing_levels_defaults_to_empty():
    raw = json.dumps(
        {"data": {"e": "depthUpdate", "E": 1, "s": "BTCUSDT", "U": 1, "u": 1}}
    )
    parsed = _parse_message(raw)
    assert isinstance(parsed, DepthDiff)
    assert parsed.bids == []
    assert parsed.asks == []


def test_raw_partition_dir_uses_utc_date_and_hour():
    event_time_ms = int(
        dt.datetime(2026, 8, 22, 10, 30, tzinfo=dt.UTC).timestamp() * 1000
    )
    path = _raw_partition_dir("btcusdt", event_time_ms)
    assert "symbol=BTCUSDT" in str(path)
    assert "date=2026-08-22" in str(path)
    assert "hour=10" in str(path)


def test_write_raw_parquet_empty_records_returns_none():
    assert _write_raw_parquet("BTCUSDT", "trade", []) is None


def test_write_raw_parquet_writes_real_readable_file(tmp_path):
    records = [
        {"symbol": "BTCUSDT", "price": 100.0, "quantity": 1.0, "captured_at_ms": 1_700_000_000_000}
    ]
    path = _write_raw_parquet("BTCUSDT", "trade", records)
    assert path is not None
    assert path.exists()

    table = pq.read_table(path)
    assert table.num_rows == 1
    assert table.column("price").to_pylist() == [100.0]


def test_write_raw_parquet_partition_path_matches_capture_timestamp():
    records = [{"symbol": "BTCUSDT", "captured_at_ms": 1_700_000_000_000}]
    path = _write_raw_parquet("BTCUSDT", "snapshot", records)
    expected_dir = _raw_partition_dir("BTCUSDT", 1_700_000_000_000)
    assert path.parent == expected_dir
