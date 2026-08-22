# Screenshots

No screenshots exist yet — this folder documents the recommended set so
the main README's demo section can reference real, repository-relative
images once they're captured, instead of inventing placeholders.

Run `streamlit run dashboard/app.py` locally (see the root README's Quick
start) and capture:

| File to add | What it should show |
|---|---|
| `dashboard-survivor-funnel.png` | The dashboard's "Survivor funnel report" section rendering `reports/survivor_funnel.md` |
| `dashboard-experiment-registry.png` | The "Experiment registry" section (populate it first via `signal_noise.experiments.tracker.ExperimentTracker.write_jsonl`, otherwise it shows its empty state) |
| `cli-capture-run.png` | Terminal output of `python -m signal_noise.data.binance_capture --symbol BTCUSDT --duration 30` showing a real completed capture |
| `cli-test-run.png` | Terminal output of `make ci` showing ruff + mypy + pytest all passing |

Once added, reference them from the root `README.md` with relative paths,
e.g. `docs/screenshots/dashboard-survivor-funnel.png`.
