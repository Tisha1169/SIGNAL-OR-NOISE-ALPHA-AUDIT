# Limitations

This document collects every known simplification and gap across the
project, in one place, rather than leaving them scattered implicitly
across code comments.

## Data

- **Only short verification captures exist so far** (30s, 45s, 120s
  BTCUSDT windows from 2026-08-22), not the multi-day capture the research
  design calls for. Every result computed in this repo so far -- DSR, PBO
  sensitivity, cost impact, regime stability, the Phase 12 survivor
  funnel -- is a **plumbing-verification run**, explicitly labeled as such
  wherever it appears, not a research finding. See `docs/data.md`.
- **True queue position, hidden/iceberg liquidity, and other
  participants' latency cannot be reconstructed** from Binance's public
  depth-diff stream. See `docs/data.md` for detail.
- A single 45-second capture never leaves one volatility/liquidity
  bucket ("low_thin"), so the regime-conditional stability analysis has
  not yet been exercised against genuine regime diversity.

## Statistics

- **DSR/PBO assume independent trials.** Systematically generated
  candidates (shared underlying features, overlapping windows) are often
  correlated, which means the multiple-testing correction as implemented
  *understates* the true penalty. See `docs/dsr.md`.
- **DSR/PBO assume i.i.d. returns within a sample** (no explicit serial-
  correlation adjustment).
- The Phase 12 survivor-funnel script uses the *actual* dispersion of
  Sharpe ratios across the 55 backtested candidates as DSR's
  `sharpe_variance` input, which is the right approach in principle -- but
  with only 55 candidates and ~45 seconds of data, that estimate itself
  has very little statistical power.

## Costs and impact

- **Market impact coefficient is an uncalibrated placeholder** (1.0), not
  fit to real data. See `docs/impact_model.md`.
- The Phase 12 script uses a single mean quoted spread across the whole
  capture for cost calculation, rather than the spread realized at each
  individual trade's actual entry/exit time.

## Signal generation

- The `order_book_imbalance` candidate family's swept "window" parameter
  is not a native parameter of the underlying feature (which is
  instantaneous); `scripts/run_survivor_analysis.py`'s dispatcher
  currently ignores it for that family rather than applying it as a
  post-hoc smoothing window. This should be reconciled before scaling up
  candidate generation further.

## Engineering

- No C++ extension has been added anywhere in this project. Per the
  design's explicit trigger condition (Section 9), C++ is only justified
  once profiling shows a real bottleneck at real data volume -- that
  volume does not exist yet (see the data limitation above), so no
  profiling has been run and no bottleneck has been found. This is stated
  explicitly rather than the absence being silently unexplained.
- The Streamlit dashboard (`dashboard/app.py`) reads only `reports/` and
  `experiments/` -- it has no live capability and makes no network calls,
  by design.

## What none of this changes

None of these limitations affect the honesty of what's been verified:
every number reported anywhere in this repository traces to code that
actually ran against real captured data or a clearly-labeled synthetic
test case (e.g. PBO's synthetic noise/skill strategy sets, DSR's
reference cases). The limitation is statistical power and data volume,
not fabrication.
