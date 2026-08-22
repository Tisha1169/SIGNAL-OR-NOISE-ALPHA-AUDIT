import pytest

from signal_noise.data.schema import DepthDiff, DepthSnapshot
from signal_noise.lob.reconstruction import (
    LOBState,
    SequenceGapError,
    apply_diff,
    bootstrap,
    replay,
)


def _snapshot(last_update_id=100, bids=None, asks=None) -> DepthSnapshot:
    return DepthSnapshot(
        symbol="BTCUSDT",
        last_update_id=last_update_id,
        bids=bids or [(99.0, 1.0), (98.0, 2.0)],
        asks=asks or [(101.0, 1.5), (102.0, 2.5)],
        captured_at_ms=0,
    )


def _diff(first_id, final_id, bids=None, asks=None, event_time_ms=0) -> DepthDiff:
    return DepthDiff(
        symbol="BTCUSDT",
        event_time_ms=event_time_ms,
        first_update_id=first_id,
        final_update_id=final_id,
        bids=bids or [],
        asks=asks or [],
        captured_at_ms=0,
    )


def test_bootstrap_drops_zero_qty_levels():
    snap = _snapshot(bids=[(99.0, 1.0), (98.0, 0.0)], asks=[(101.0, 1.0)])
    state = bootstrap(snap)
    assert 98.0 not in state.bids
    assert state.bids[99.0] == 1.0


def test_best_bid_ask_mid_spread():
    state = LOBState(bids={99.0: 1.0, 98.0: 2.0}, asks={101.0: 1.0, 102.0: 1.0})
    assert state.best_bid() == 99.0
    assert state.best_ask() == 101.0
    assert state.mid_price() == 100.0
    assert state.spread() == 2.0


def test_empty_book_has_no_bbo():
    state = LOBState()
    assert state.best_bid() is None
    assert state.mid_price() is None
    assert state.spread() is None


def test_top_levels_sorted_correctly():
    state = LOBState(bids={99.0: 1.0, 100.0: 1.0, 95.0: 1.0}, asks={105.0: 1.0, 101.0: 1.0})
    top_bids, top_asks = state.top_levels(2)
    assert [p for p, _ in top_bids] == [100.0, 99.0]
    assert [p for p, _ in top_asks] == [101.0, 105.0]


def test_apply_diff_updates_level():
    state = LOBState(bids={99.0: 1.0}, asks={101.0: 1.0}, last_update_id=100)
    diff = _diff(101, 101, bids=[(99.0, 5.0)])
    new_state = apply_diff(state, diff)
    assert new_state.bids[99.0] == 5.0
    assert new_state.last_update_id == 101


def test_apply_diff_removes_level_on_zero_qty():
    state = LOBState(bids={99.0: 1.0}, last_update_id=100)
    diff = _diff(101, 101, bids=[(99.0, 0.0)])
    new_state = apply_diff(state, diff)
    assert 99.0 not in new_state.bids


def test_apply_diff_does_not_mutate_original_by_default():
    state = LOBState(bids={99.0: 1.0}, last_update_id=100)
    diff = _diff(101, 101, bids=[(99.0, 5.0)])
    apply_diff(state, diff)
    assert state.bids[99.0] == 1.0  # original untouched


def test_apply_diff_raises_on_sequence_gap():
    state = LOBState(bids={}, last_update_id=100)
    diff = _diff(105, 110)  # expected first_update_id = 101
    with pytest.raises(SequenceGapError):
        apply_diff(state, diff)


def test_replay_applies_straddling_and_subsequent_diffs():
    snap = _snapshot(last_update_id=100)
    diffs = [
        _diff(95, 99),  # fully covered by snapshot, should be skipped
        _diff(98, 101, bids=[(99.0, 9.0)]),  # straddles snapshot.last_update_id
        _diff(102, 102, asks=[(101.0, 3.0)]),
    ]
    results = list(replay(snap, diffs))
    assert len(results) == 2  # the covered diff was skipped
    _, first_state = results[0]
    assert first_state.bids[99.0] == 9.0
    _, final_state = results[1]
    assert final_state.asks[101.0] == 3.0
    assert final_state.last_update_id == 102


def test_replay_raises_when_first_relevant_diff_does_not_straddle():
    snap = _snapshot(last_update_id=100)
    diffs = [_diff(105, 110)]  # gap: doesn't cover last_update_id+1=101
    with pytest.raises(SequenceGapError):
        list(replay(snap, diffs))


def test_replay_raises_on_gap_between_diffs():
    snap = _snapshot(last_update_id=100)
    diffs = [
        _diff(98, 101),
        _diff(105, 110),  # gap after 101
    ]
    with pytest.raises(SequenceGapError):
        list(replay(snap, diffs))


def test_replay_empty_diffs_yields_nothing():
    snap = _snapshot(last_update_id=100)
    assert list(replay(snap, [])) == []
