import json

import pytest

from signal_noise.signals.registry import CandidateSignal, SignalRegistry


def _candidate(**overrides) -> CandidateSignal:
    defaults = dict(family="orderbook", feature_fn="mid_price", params={}, transform="none")
    defaults.update(overrides)
    return CandidateSignal(**defaults)


def test_signal_id_is_deterministic():
    a = _candidate()
    b = _candidate()
    assert a.signal_id == b.signal_id


def test_signal_id_differs_by_params():
    a = _candidate(params={"window": 10})
    b = _candidate(params={"window": 30})
    assert a.signal_id != b.signal_id


def test_signal_id_differs_by_transform():
    a = _candidate(transform="none")
    b = _candidate(transform="zscore")
    assert a.signal_id != b.signal_id


def test_register_returns_stable_id():
    registry = SignalRegistry()
    candidate = _candidate()
    id1 = registry.register(candidate)
    id2 = registry.register(candidate)
    assert id1 == id2
    assert len(registry) == 1  # idempotent, not duplicated


def test_register_distinct_candidates():
    registry = SignalRegistry()
    registry.register(_candidate(params={"window": 10}))
    registry.register(_candidate(params={"window": 30}))
    assert len(registry) == 2


def test_mark_failed_retains_record():
    registry = SignalRegistry()
    signal_id = registry.register(_candidate())
    registry.mark_failed(signal_id, "insufficient data")
    record = registry.get(signal_id)
    assert record.status == "failed"
    assert record.failure_reason == "insufficient data"
    assert len(registry) == 1  # failure does not remove the record


def test_mark_failed_unknown_id_raises():
    registry = SignalRegistry()
    with pytest.raises(KeyError):
        registry.mark_failed("nonexistent", "reason")


def test_failed_records_filters_correctly():
    registry = SignalRegistry()
    ok_id = registry.register(_candidate(params={"window": 10}))
    bad_id = registry.register(_candidate(params={"window": 30}))
    registry.mark_failed(bad_id, "boom")
    failed = registry.failed_records()
    assert len(failed) == 1
    assert failed[0].candidate.signal_id == bad_id
    assert ok_id != bad_id


def test_jsonl_roundtrip(tmp_path):
    registry = SignalRegistry()
    signal_id = registry.register(_candidate(params={"window": 10}))
    fail_id = registry.register(_candidate(params={"window": 30}))
    registry.mark_failed(fail_id, "boom")

    path = tmp_path / "registry.jsonl"
    registry.write_jsonl(path)

    lines = path.read_text().strip().split("\n")
    assert len(lines) == 2
    for line in lines:
        json.loads(line)  # valid JSON

    reloaded = SignalRegistry.read_jsonl(path)
    assert len(reloaded) == 2
    assert reloaded.get(signal_id).status == "registered"
    assert reloaded.get(fail_id).status == "failed"
    assert reloaded.get(fail_id).failure_reason == "boom"
