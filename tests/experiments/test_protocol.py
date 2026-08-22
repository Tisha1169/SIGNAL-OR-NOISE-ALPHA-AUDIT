import pytest

from signal_noise.experiments.protocol import (
    ExperimentPhase,
    ExperimentProtocol,
    ProtocolViolation,
)


def test_starts_in_explore_phase():
    protocol = ExperimentProtocol()
    assert protocol.current_phase == ExperimentPhase.EXPLORE
    assert not protocol.is_frozen


def test_happy_path_full_lifecycle():
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    assert protocol.current_phase == ExperimentPhase.FREEZE
    assert protocol.is_frozen
    assert protocol.freeze_commit == "abc123"

    protocol.run_audit()
    assert protocol.current_phase == ExperimentPhase.AUDIT

    protocol.run_final_oos()
    assert protocol.current_phase == ExperimentPhase.FINAL_OOS


def test_cannot_run_audit_before_freeze():
    protocol = ExperimentProtocol()
    with pytest.raises(ProtocolViolation):
        protocol.run_audit()


def test_cannot_run_final_oos_before_audit():
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    with pytest.raises(ProtocolViolation):
        protocol.run_final_oos()


def test_cannot_freeze_twice():
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    with pytest.raises(ProtocolViolation):
        protocol.freeze("def456")


def test_cannot_run_audit_twice():
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    protocol.run_audit()
    with pytest.raises(ProtocolViolation):
        protocol.run_audit()


def test_cannot_touch_final_oos_twice():
    """The core guarantee: the final holdout is touched exactly once."""
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    protocol.run_audit()
    protocol.run_final_oos()
    with pytest.raises(ProtocolViolation):
        protocol.run_final_oos()


def test_freeze_requires_nonempty_commit():
    protocol = ExperimentProtocol()
    with pytest.raises(ProtocolViolation):
        protocol.freeze("")


def test_cannot_freeze_from_audit_or_final_oos_phase():
    protocol = ExperimentProtocol()
    protocol.freeze("abc123")
    protocol.run_audit()
    with pytest.raises(ProtocolViolation):
        protocol.freeze("xyz789")
