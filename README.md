# Signal or Noise

**Auditing microstructure alpha for survivability under multiple-testing correction, market impact, and regime shift.**

## Research question

> After systematically mining a large universe of order-book-derived candidate
> signals from real crypto limit-order-book data, how many apparently
> promising signals remain statistically credible after correcting for
> multiple testing, realistic transaction costs and market impact, and regime
> changes — and what characteristics distinguish the survivors from the false
> discoveries?

The deliverable is a **funnel**, not a headline Sharpe ratio: *N candidates
tested → so many looked promising → so many survived DSR/PBO → so many
survived costs and impact → so many survived regime stability → so many
survived a frozen out-of-sample holdout → what distinguishes the survivors.*
If the honest answer is "almost none survived," that is a successful,
reportable result.

## Status: Phase 1 (scaffolding)

This repository is being built incrementally, phase by phase, bottom-up. See
[the roadmap](#roadmap) below. Nothing beyond Phase 1 should be assumed
implemented until its own phase's tests pass.

## Architecture

```
Binance L2 depth-diff + trade WebSocket  +  REST snapshot (bootstrap)
                    |
                    v
Raw capture (append-only, immutable)
                    |
                    v
Data validation (gaps, duplicates, monotonicity, clock skew)
                    |
                    v
Storage: Parquet (partitioned) + DuckDB catalog
                    |
                    v
LOB reconstruction (snapshot + diff replay)
                    |
                    v
Feature engine (order-book, order-flow, liquidity, volatility, toxicity)
                    |
                    v
Signal generation (systematic candidate registry)
                    |
                    v
Event-aware backtest engine (purged + embargoed walk-forward CV)
                    |
        +-----------+-----------+
        v                       v
Statistical audit          Cost & impact layer
  (DSR, CSCV/PBO,            (fees, spread, square-root
   multiple-testing)          market impact, sensitivity)
        +-----------+-----------+
                    v
Regime-conditional stability (vol/liquidity buckets first)
                    v
Frozen out-of-sample evaluation (explore -> freeze -> audit -> final OOS)
                    v
Survivor / failure analysis (the actual research centerpiece)
                    v
Reporting (research paper, experiment registry, dashboard)
```

Costs/impact and the statistical audit run as two **independent branches**
off the same backtest output, so the survivor analysis can distinguish
*why* each candidate died (statistically indistinguishable from noise, vs.
real but untradeable after costs).

## Scope boundaries (explicit)

- No LSTM/deep-learning-first design.
- No sentiment/LLM/chatbot layer.
- No blockchain framing beyond "the exchange is a convenient free data source."
- No dashboard-first framing — the dashboard reads precomputed results only.
- No claim of live trading profitability, anywhere.
- C++ is an optional, later performance extension, added only if profiling
  proves a real bottleneck.

## Quick start

```bash
pip install -e ".[dev]"
pytest
python -m signal_noise.data.binance_capture --symbol BTCUSDT --duration 30
```

## Repository structure

```
configs/        typed YAML configuration (data, backtest, costs, experiments, regimes)
src/signal_noise/
  data/         capture, validation, storage
  lob/          order-book reconstruction
  features/     order-book/order-flow/liquidity/volatility/toxicity/temporal features
  signals/      candidate registry + systematic generator
  backtest/     event-aware backtest engine, purged/embargoed CV, leakage checks
  statistics/   DSR, CSCV/PBO, multiple-testing corrections
  costs/        transaction costs, market impact
  regimes/      vol/liquidity bucket stability
  experiments/  experiment tracker + explore/freeze/audit/final-OOS protocol
  reporting/    survivor funnel, charts
tests/          mirrors src/signal_noise/ layout
docs/           methodology, data, leakage, DSR, PBO, impact model, limitations
experiments/    experiment_registry.jsonl + per-experiment configs
reports/        generated research paper, charts, tables
dashboard/      Streamlit app over reports/ + experiments/ only
```

## Roadmap

| Week | Phase | Gate |
|---|---|---|
| 1 | Architecture + scaffolding | `pytest` green on skeleton tests |
| 2 | Capture, validation, storage | Quality report on real multi-day capture |
| 3 | LOB reconstruction | Reconstruction tests pass; limitations documented |
| 4 | Feature engine | Every feature has a leakage test |
| 5 | Signal generation framework | Registry logs all candidates, incl. a known-null |
| 6 | Backtest engine | Leakage test suite catches a deliberately-leaky signal |
| 7 | DSR | Matches hand-computed reference cases |
| 8 | CSCV / PBO | Behaves as theory predicts on synthetic overfitting |
| 9 | Costs + market impact | Survivor count computed under 1x/2x/3x cost scenarios |
| 10 | Regime analysis | Regime-conditional survivor counts computed |
| 11 | Final OOS | Freeze git-tagged before holdout is touched |
| 12 | Survivor analysis | Funnel traces to real experiment records |
| 13 | Research paper, docs, dashboard | Dashboard reads only precomputed results |
| 14 | Testing, benchmarking, interview prep | `make test` and `make lint` green |

## License

MIT
