# Methodology

## Research question

> After systematically mining a large universe of order-book-derived
> candidate signals from real crypto limit-order-book data, how many
> apparently promising signals remain statistically credible after
> correcting for multiple testing, realistic transaction costs and market
> impact, and regime changes -- and what characteristics distinguish the
> survivors from the false discoveries?

## Pipeline, phase by phase

1. **Capture** (`signal_noise.data.binance_capture`): real REST snapshot +
   WebSocket diff-depth/trade streams from Binance's public endpoints. See
   `docs/data.md` for the capture-order bug found and fixed in Phase 3, and
   for the honest limitation that only short verification captures exist
   so far -- the multi-day research capture is a known, tracked gap.

2. **Validation** (`signal_noise.data.quality`): sequence-gap, duplicate,
   timestamp-monotonicity, and clock-skew checks, producing a
   `DataQualityReport` per capture session.

3. **Storage** (`signal_noise.data.storage`): partitioned Parquet
   (`raw/clean/lob/features/signals/experiments/results`) plus a DuckDB
   catalog querying the partitions directly.

4. **LOB reconstruction** (`signal_noise.lob.reconstruction`): snapshot +
   diff replay per Binance's documented bootstrap procedure, raising
   `SequenceGapError` rather than silently returning a stale book on any
   break in the update-id chain.

5. **Features** (`signal_noise.features.*`): order-book, liquidity,
   order-flow, volatility, and toxicity features, all built on
   `temporal.py`'s trailing-window primitives so leakage-safety is
   structural, not per-feature discipline. Every feature has a
   truncation-invariance test proving row t's value is unaffected by rows
   after it.

6. **Signal generation** (`signal_noise.signals.*`): a systematic sweep
   (feature x window x normalization), explicitly bounded, registered in
   a `SignalRegistry` that retains failed candidates rather than silently
   dropping them -- plus a synthetic known-null candidate for calibration.

7. **Backtest** (`signal_noise.backtest.*`): an event-driven simulator
   with explicit signal/execution/exit timestamps and next-tick fill
   resolution (never a price that existed before it was achievable), a
   purged + embargoed walk-forward CV splitter, and a reusable
   no-lookahead checker proven to catch both an obvious and a subtle
   (centered-window) leakage bug.

8. **Statistical audit** (`signal_noise.statistics.*`): DSR and CSCV/PBO
   implemented from their published derivations (see `docs/dsr.md`,
   `docs/pbo.md`), plus Bonferroni/BH-FDR as a documented cross-check.

9. **Costs and impact** (`signal_noise.costs.*`): realized-spread-based
   transaction costs and a square-root market impact model with an
   explicit 1x/2x/3x sensitivity sweep (see `docs/impact_model.md`).

10. **Regime stability** (`signal_noise.regimes.stability`): volatility/
    liquidity bucket classification and regime-conditional performance,
    run first and always -- an HMM stays disabled until bucket-level
    results show instability bucketing can't explain.

11. **Experiment protocol** (`signal_noise.experiments.*`): mechanically
    enforces explore -> freeze -> audit -> final_oos, so the final holdout
    is provably touched exactly once.

12. **Survivor analysis** (`signal_noise.reporting.survivor_funnel`): the
    actual centerpiece -- cumulative funnel counts and a characterization
    of what distinguishes survivors from failures.

## Why a custom backtester, not a generic library

A generic vectorized backtesting library applies returns to positions in
one array operation, which hides exactly the look-ahead bugs this project
exists to catch (see `docs/leakage.md`). The custom event-aware engine
makes signal/decision/execution timing explicit and resolves fills
against real tick-level data, so a leakage bug shows up as a concrete,
inspectable trade rather than a silently-inflated vectorized return.

## Why DSR/PBO are cited, not reinvented

Both are implemented from their published derivations (Bailey & Lopez de
Prado 2012/2014; Bailey, Borwein, Lopez de Prado & Zhu 2014), using
`scipy.stats.norm` only as the standard-normal CDF/PPF primitive. No novel
statistical methodology is claimed anywhere in this project.

## No deep learning, no live-trading claim

Per the project's scope boundaries: no LSTM/deep-learning-first design
anywhere in the pipeline, and no claim of live trading profitability
anywhere in the repo or in any generated report. The `reports/` directory
and dashboard state this explicitly.
