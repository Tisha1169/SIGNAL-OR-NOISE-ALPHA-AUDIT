"""Streamlit dashboard over precomputed results only.

This dashboard reads exclusively from `reports/` and `experiments/` -- it
never calls the exchange, never runs a backtest, and has no live
capability by design. Run it with:

    streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "reports"
EXPERIMENTS_DIR = REPO_ROOT / "experiments"

st.set_page_config(page_title="Signal or Noise", layout="wide")

st.title("Signal or Noise: Alpha Audit")
st.caption(
    "Auditing microstructure alpha for survivability under multiple-testing "
    "correction, market impact, and regime shift. This dashboard reads only "
    "precomputed reports and experiment records -- no live data, no claim "
    "of live trading profitability."
)

st.divider()

st.header("Survivor funnel report")
funnel_report_path = REPORTS_DIR / "survivor_funnel.md"
if funnel_report_path.exists():
    st.markdown(funnel_report_path.read_text())
else:
    st.info(
        "No survivor funnel report found yet. Run "
        "`python scripts/run_survivor_analysis.py` to generate one."
    )

st.divider()

st.header("Experiment registry")
registry_path = EXPERIMENTS_DIR / "experiment_registry.jsonl"
if registry_path.exists() and registry_path.stat().st_size > 0:
    records = []
    with registry_path.open("r") as fh:
        for line in fh:
            if line.strip():
                records.append(json.loads(line))
    st.write(f"{len(records)} experiment records logged.")
    st.dataframe(records)
else:
    st.info(
        "No experiment registry found yet at "
        f"`{registry_path.relative_to(REPO_ROOT)}`. This is populated by "
        "signal_noise.experiments.tracker.ExperimentTracker.write_jsonl()."
    )

st.divider()

st.header("Other reports")
other_reports = sorted(
    p for p in REPORTS_DIR.glob("*.md") if p.name != "survivor_funnel.md"
) if REPORTS_DIR.exists() else []
if other_reports:
    for report_path in other_reports:
        with st.expander(report_path.name):
            st.markdown(report_path.read_text())
else:
    st.info("No other reports found in reports/.")
