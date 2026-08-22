"""The candidate signal registry: every candidate that is ever generated --
including ones that later fail or get discarded -- gets a unique, stable
`signal_id` and a logged record. This is the reproducibility backbone for
the multiple-testing correction in Phase 7-8: the statistical audit needs
the *true* count of trials, and that count only means something if nothing
generated was quietly dropped from the record.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class CandidateSignal:
    """One systematically-generated candidate: a feature, transformed and
    parameterized in a specific way. `signal_id` is a deterministic hash of
    the identifying fields, so regenerating the same candidate always
    produces the same id (needed for experiment reproducibility)."""

    family: str  # e.g. "orderbook", "orderflow", "volatility", "synthetic_null"
    feature_fn: str  # e.g. "order_book_imbalance", "rolling_signed_volume"
    params: dict[str, int | float | str]
    transform: str = "identity"  # e.g. "identity", "zscore", "diff"
    is_synthetic_null: bool = False

    @property
    def signal_id(self) -> str:
        payload = json.dumps(
            {
                "family": self.family,
                "feature_fn": self.feature_fn,
                "params": self.params,
                "transform": self.transform,
                "is_synthetic_null": self.is_synthetic_null,
            },
            sort_keys=True,
        )
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
        return f"{self.family}__{self.feature_fn}__{digest}"


@dataclass
class RegistryRecord:
    """A logged registry entry: the candidate plus its outcome. `status`
    starts as "registered" and may later be updated to "failed" with a
    reason -- failures are retained, never deleted, per the research
    design's requirement that failed candidates stay in the record."""

    candidate: CandidateSignal
    status: str = "registered"  # "registered" | "failed"
    failure_reason: str | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


class SignalRegistry:
    """In-memory registry with JSONL persistence. Registration is
    idempotent: re-registering an identical candidate returns the same
    signal_id without creating a duplicate record."""

    def __init__(self) -> None:
        self._records: dict[str, RegistryRecord] = {}

    def register(self, candidate: CandidateSignal) -> str:
        signal_id = candidate.signal_id
        if signal_id not in self._records:
            self._records[signal_id] = RegistryRecord(candidate=candidate)
        return signal_id

    def mark_failed(self, signal_id: str, reason: str) -> None:
        if signal_id not in self._records:
            raise KeyError(f"unknown signal_id: {signal_id!r}")
        record = self._records[signal_id]
        record.status = "failed"
        record.failure_reason = reason

    def get(self, signal_id: str) -> RegistryRecord:
        return self._records[signal_id]

    def __len__(self) -> int:
        return len(self._records)

    def __contains__(self, signal_id: str) -> bool:
        return signal_id in self._records

    def all_records(self) -> list[RegistryRecord]:
        return list(self._records.values())

    def failed_records(self) -> list[RegistryRecord]:
        return [r for r in self._records.values() if r.status == "failed"]

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as fh:
            for record in self._records.values():
                fh.write(json.dumps(record.to_dict()) + "\n")

    @classmethod
    def read_jsonl(cls, path: Path) -> SignalRegistry:
        registry = cls()
        with path.open("r") as fh:
            for line in fh:
                if not line.strip():
                    continue
                raw = json.loads(line)
                candidate = CandidateSignal(**raw["candidate"])
                registry._records[candidate.signal_id] = RegistryRecord(
                    candidate=candidate,
                    status=raw["status"],
                    failure_reason=raw["failure_reason"],
                )
        return registry
