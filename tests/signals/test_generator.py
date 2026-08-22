from signal_noise.signals.generator import (
    generate_candidates,
    generate_full_registry,
    register_known_null_candidate,
)
from signal_noise.signals.registry import SignalRegistry


def test_generate_candidates_produces_no_duplicates():
    registry = SignalRegistry()
    signal_ids = generate_candidates(registry)
    assert len(signal_ids) == len(set(signal_ids))
    assert len(registry) == len(signal_ids)


def test_generate_candidates_is_bounded_by_config():
    registry = SignalRegistry()
    small = generate_candidates(registry, windows=(10,), normalizations=("none",))
    registry_large = SignalRegistry()
    large = generate_candidates(
        registry_large, windows=(10, 30, 100), normalizations=("none", "zscore")
    )
    assert len(large) > len(small)


def test_generate_candidates_dozens_to_low_hundreds():
    registry = SignalRegistry()
    signal_ids = generate_candidates(registry)
    # Roadmap requires "dozens-low hundreds", not an uncontrolled explosion.
    assert 20 <= len(signal_ids) <= 500


def test_known_null_candidate_is_flagged():
    registry = SignalRegistry()
    signal_id = register_known_null_candidate(registry)
    record = registry.get(signal_id)
    assert record.candidate.is_synthetic_null is True
    assert record.candidate.family == "synthetic_null"


def test_known_null_candidate_different_seeds_distinct():
    registry = SignalRegistry()
    id1 = register_known_null_candidate(registry, seed=0)
    id2 = register_known_null_candidate(registry, seed=1)
    assert id1 != id2


def test_generate_full_registry_includes_null_and_real_candidates():
    registry = generate_full_registry(null_seeds=(0, 1, 2))
    nulls = [r for r in registry.all_records() if r.candidate.is_synthetic_null]
    reals = [r for r in registry.all_records() if not r.candidate.is_synthetic_null]
    assert len(nulls) == 3
    assert len(reals) > 0


def test_regenerating_same_config_gives_same_signal_ids():
    registry1 = generate_full_registry()
    registry2 = generate_full_registry()
    ids1 = {r.candidate.signal_id for r in registry1.all_records()}
    ids2 = {r.candidate.signal_id for r in registry2.all_records()}
    assert ids1 == ids2
