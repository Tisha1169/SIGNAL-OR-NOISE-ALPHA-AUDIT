import json

from signal_noise.experiments.tracker import ExperimentTracker


def test_log_returns_experiment_id():
    tracker = ExperimentTracker()
    experiment_id = tracker.log(phase="explore", params={"window": 10})
    assert experiment_id.startswith("explore__")
    assert len(tracker) == 1


def test_log_repeated_identical_params_is_not_deduplicated():
    """Unlike SignalRegistry, re-running the same params in the same phase
    is meaningful (e.g. a reproducibility check) and must be retained, not
    collapsed into a single record."""
    tracker = ExperimentTracker()
    tracker.log(phase="explore", params={"window": 10})
    tracker.log(phase="explore", params={"window": 10})
    assert len(tracker) == 2


def test_records_for_phase_filters_correctly():
    tracker = ExperimentTracker()
    tracker.log(phase="explore", params={"a": 1})
    tracker.log(phase="freeze", params={"a": 1}, git_commit="abc123")
    tracker.log(phase="explore", params={"a": 2})
    assert len(tracker.records_for_phase("explore")) == 2
    assert len(tracker.records_for_phase("freeze")) == 1


def test_results_and_git_commit_stored():
    tracker = ExperimentTracker()
    tracker.log(
        phase="audit",
        params={"n_trials": 55},
        results={"dsr": 0.01, "pbo": 0.6},
        git_commit="deadbeef",
    )
    record = tracker.all_records()[0]
    assert record.results == {"dsr": 0.01, "pbo": 0.6}
    assert record.git_commit == "deadbeef"


def test_jsonl_roundtrip(tmp_path):
    tracker = ExperimentTracker()
    tracker.log(phase="explore", params={"window": 10}, results={"sharpe": 0.3})
    tracker.log(phase="freeze", params={"window": 10}, git_commit="abc123")

    path = tmp_path / "experiments.jsonl"
    tracker.write_jsonl(path)

    lines = path.read_text().strip().split("\n")
    assert len(lines) == 2
    for line in lines:
        json.loads(line)

    reloaded = ExperimentTracker.read_jsonl(path)
    assert len(reloaded) == 2
    assert reloaded.all_records()[0].results == {"sharpe": 0.3}
    assert reloaded.all_records()[1].git_commit == "abc123"


def test_write_jsonl_appends_across_multiple_calls(tmp_path):
    path = tmp_path / "experiments.jsonl"
    tracker1 = ExperimentTracker()
    tracker1.log(phase="explore", params={"a": 1})
    tracker1.write_jsonl(path)

    tracker2 = ExperimentTracker()
    tracker2.log(phase="explore", params={"a": 2})
    tracker2.write_jsonl(path)

    reloaded = ExperimentTracker.read_jsonl(path)
    assert len(reloaded) == 2


def test_read_jsonl_missing_file_returns_empty_tracker(tmp_path):
    tracker = ExperimentTracker.read_jsonl(tmp_path / "nonexistent.jsonl")
    assert len(tracker) == 0
