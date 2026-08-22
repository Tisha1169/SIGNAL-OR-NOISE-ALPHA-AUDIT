"""Experiment tracker: every run of the pipeline (any phase) is logged with
a unique experiment_id, the params it ran with, its results, and (where
available) the git commit it ran at -- the reproducibility backbone
alongside signal_noise.signals.registry.SignalRegistry. Nothing here
computes anything; it only records what was already computed elsewhere.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ExperimentRecord:
    phase: str  # "explore" | "freeze" | "audit" | "final_oos"
    params: dict[str, Any]
    results: dict[str, Any] = field(default_factory=dict)
    git_commit: str | None = None

    @property
    def experiment_id(self) -> str:
        payload = json.dumps(
            {"phase": self.phase, "params": self.params, "git_commit": self.git_commit},
            sort_keys=True,
            default=str,
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        return f"{self.phase}__{digest}"


class ExperimentTracker:
    """Append-only JSONL log of ExperimentRecords. Unlike SignalRegistry,
    records are NOT deduplicated by id -- re-running the identical params
    in the identical phase is itself meaningful information (e.g.
    reproducibility verification), so every log() call appends a new
    entry even if its experiment_id repeats."""

    def __init__(self) -> None:
        self._records: list[ExperimentRecord] = []

    def log(
        self,
        phase: str,
        params: dict[str, Any],
        results: dict[str, Any] | None = None,
        git_commit: str | None = None,
    ) -> str:
        record = ExperimentRecord(
            phase=phase, params=params, results=results or {}, git_commit=git_commit
        )
        self._records.append(record)
        return record.experiment_id

    def all_records(self) -> list[ExperimentRecord]:
        return list(self._records)

    def records_for_phase(self, phase: str) -> list[ExperimentRecord]:
        return [r for r in self._records if r.phase == phase]

    def __len__(self) -> int:
        return len(self._records)

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as fh:
            for record in self._records:
                fh.write(json.dumps(asdict(record), default=str) + "\n")

    @classmethod
    def read_jsonl(cls, path: Path) -> ExperimentTracker:
        tracker = cls()
        if not path.exists():
            return tracker
        with path.open("r") as fh:
            for line in fh:
                if not line.strip():
                    continue
                raw = json.loads(line)
                tracker._records.append(
                    ExperimentRecord(
                        phase=raw["phase"],
                        params=raw["params"],
                        results=raw["results"],
                        git_commit=raw["git_commit"],
                    )
                )
        return tracker
