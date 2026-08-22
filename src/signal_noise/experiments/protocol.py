"""Enforces the explore -> freeze -> audit -> final_oos gating mechanically,
so "the final holdout is touched exactly once, after a git-tagged freeze"
is a property the code guarantees rather than a discipline someone has to
remember to follow.

Phase meanings (see configs/experiments.yaml and docs/experiment_protocol.md):
  explore    -- unrestricted iteration; no holdout access.
  freeze     -- methodology (features, signal registry, backtest config,
                statistical thresholds) is frozen and tied to a specific
                git commit; nothing about the method may change after this.
  audit      -- the frozen methodology is run once on the audit split.
  final_oos  -- the frozen methodology is run exactly once on the final
                holdout split.
"""

from __future__ import annotations

from enum import StrEnum


class ExperimentPhase(StrEnum):
    EXPLORE = "explore"
    FREEZE = "freeze"
    AUDIT = "audit"
    FINAL_OOS = "final_oos"


class ProtocolViolation(RuntimeError):
    """Raised when an operation would break the explore/freeze/audit/
    final_oos discipline (e.g. touching the final holdout twice, or before
    freezing methodology)."""


class ExperimentProtocol:
    def __init__(self) -> None:
        self._current_phase = ExperimentPhase.EXPLORE
        self._freeze_commit: str | None = None
        self._audit_run = False
        self._final_oos_run = False

    @property
    def current_phase(self) -> ExperimentPhase:
        return self._current_phase

    @property
    def is_frozen(self) -> bool:
        return self._freeze_commit is not None

    @property
    def freeze_commit(self) -> str | None:
        return self._freeze_commit

    def freeze(self, git_commit: str) -> None:
        if self._current_phase != ExperimentPhase.EXPLORE:
            raise ProtocolViolation(
                f"can only freeze from the explore phase, currently in "
                f"{self._current_phase.value}"
            )
        if not git_commit:
            raise ProtocolViolation("freeze requires a non-empty git_commit to tag")
        self._freeze_commit = git_commit
        self._current_phase = ExperimentPhase.FREEZE

    def run_audit(self) -> None:
        if self._current_phase != ExperimentPhase.FREEZE:
            raise ProtocolViolation(
                f"must freeze before running audit, currently in {self._current_phase.value}"
            )
        if self._audit_run:
            raise ProtocolViolation("audit has already been run once; methodology is frozen")
        self._audit_run = True
        self._current_phase = ExperimentPhase.AUDIT

    def run_final_oos(self) -> None:
        if self._final_oos_run:
            raise ProtocolViolation(
                "the final OOS holdout has already been touched exactly once"
            )
        if self._current_phase != ExperimentPhase.AUDIT:
            raise ProtocolViolation(
                f"must complete audit before touching the final OOS holdout, "
                f"currently in {self._current_phase.value}"
            )
        self._final_oos_run = True
        self._current_phase = ExperimentPhase.FINAL_OOS
