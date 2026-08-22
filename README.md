# Signal or Noise

**Auditing crypto microstructure alpha for survivability under multiple-testing correction, transaction costs, market impact, and regime shift.**

[![CI](https://github.com/Tisha1169/Signal-or-Noise/actions/workflows/ci.yml/badge.svg)](https://github.com/Tisha1169/Signal-or-Noise/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![Tests](https://img.shields.io/badge/tests-219%20passing-brightgreen)
![Lint](https://img.shields.io/badge/ruff-clean-brightgreen)
![Types](https://img.shields.io/badge/mypy-clean-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## TL;DR

Most retail "trading signal" projects backtest one idea, get a good-looking
Sharpe ratio, and stop. This project does the opposite: it systematically
generates **55 candidate signals** from real Binance order-book data, then
runs every one of them through the same statistical gauntlet a quant
research desk would use to reject false discoveries — a **Deflated Sharpe
Ratio** correction for multiple testing, a **Probability of Backtest
Overfitting** check, realistic **transaction costs and market impact**,
and **regime-conditional stability**. The honest result on the data
captured so far: **0 of 55 candidates survive.** That's not a bug — it's
the point. The deliverable is a *funnel* (how many signals looked
promising → how many survived each statistical gate → what distinguishes
the ones that did), not a cherry-picked headline number.

Everything below is backed by real, runnable code: **219 automated tests**,
a **clean CI pipeline** (Python 3.11 & 3.12, `ruff`, `mypy`, `pytest`), and
every metric in this README traces to a script that actually ran against
real captured market data — nothing here is simulated for effect.

**Repository:** [github.com/Tisha1169/Signal-or-Noise](https://github.com/Tisha1169/Signal-or-Noise)
**Live demo:** none — this is a research/analysis pipeline with a local
Streamlit dashboard over precomputed results (see [Dashboard](#dashboard-walkthrough)), not a hosted web app. Run it in under a minute with the [Quick start](#quick-start) below.

---

## Table of contents

- [Why this project matters](#why-this-project-matters)
- [Problem statement](#problem-statement)
- [Key capabilities](#key-capabilities)
- [Results so far](#results-so-far-honest-numbers-not-a-sales-pitch)
- [Tech stack](#tech-stack)
- [System architecture](#system-architecture)
- [End-to-end data pipeline](#end-to-end-data-pipeline)
- [Data model](#data-model)
- [Statistical audit methodology](#statistical-audit-methodology)
- [Survivor funnel workflow](#survivor-funnel-workflow)
- [Experiment protocol](#experiment-protocol-explore--freeze--audit--final-oos)
- [Dashboard walkthrough](#dashboard-walkthrough)
- [KPIs / metrics summary](#kpis--metrics-summary)
- [Evaluation methodology & limitations](#evaluation-methodology--limitations)
- [Real bugs found and fixed](#real-bugs-found-and-fixed)
- [Deployment](#deployment)
- [Local setup](#local-setup)
- [Security & secrets handling](#security--secrets-handling)
- [Testing & CI](#testing--ci)
- [Repository structure](#repository-structure)
- [Screenshots](#screenshots)
- [Project roadmap](#project-roadmap)
- [Future improvements](#future-improvements)
- [License](#license)

---

## Why this project matters

This isn't a "train a model, report accuracy" exercise. It's built around
the question every quantitative research process eventually has to face:
**if you test enough signals, some will look good by pure chance — how do
you tell the difference between a real edge and a statistical accident?**
That question, and the engineering discipline required to answer it
honestly, is directly relevant to roles that live and die by not fooling
themselves with noisy data:

| Role | Why this project is relevant |
|---|---|
| **Quantitative Researcher / Developer** | Implements DSR, CSCV/PBO, and purged walk-forward CV from their published derivations — not imported black-boxes — with reference-case unit tests |
| **Risk Analyst / Risk Manager** | The entire pipeline exists to reject false-positive "edges" before they reach capital — the same discipline applies to any risk-scoring or model-validation function |
| **Data / Analytics Engineer** | A real medallion-style data lake (raw → clean → lob → features → signals → experiments → results), typed configs, a reproducible experiment registry, and a CI pipeline with zero external dependencies |
| **Business / BI Analyst** | The survivor funnel *is* a business-facing analysis pattern: N candidates → filtered by gate → what characterizes the ones that made it through, reported clearly with real numbers |
| **Research / ML Engineer** | Leakage-safety is enforced structurally (causal-only primitives) and tested by proving the checker catches two real classes of lookahead bugs, including a subtle one |
| **Software / Platform Engineer** | Full test coverage, `mypy`-clean typing, profiling-driven optimization (a real 21% speedup, verified before/after), Docker packaging, and a CI pipeline that runs in under a minute with no secrets |

If you're evaluating this project as a portfolio piece: the interesting
part isn't the code that generates signals, it's the code that
**systematically kills bad ones** — and is honest when nothing survives.

---

## Problem statement

> After systematically mining a large universe of order-book-derived
> candidate signals from real crypto limit-order-book data, how many
> apparently promising signals remain statistically credible after
> correcting for multiple testing, realistic transaction costs and market
> impact, and regime changes — and what characteristics distinguish the
> survivors from the false discoveries?

**Business framing:** any process that searches a large space of
candidate signals for a strategy, a fraud rule, a marketing lever, or a
risk flag runs into the same trap — with enough candidates, *some* will
look statistically significant purely by chance. Answering "how many
survive rigorous correction, and why" is a general-purpose analytical
skill, not a crypto-specific one; crypto order-book data is simply a free,
high-frequency, publicly available dataset well-suited to generating a
*large* number of testable candidates quickly.

The deliverable is a **funnel**, not a headline Sharpe ratio: *N
candidates tested → so many looked promising → so many survived DSR/PBO →
so many survived costs and impact → so many survived regime stability →
so many survived a frozen out-of-sample holdout → what distinguishes the
survivors.* If the honest answer is "almost none survived," that is a
successful, reportable result — and is in fact the current result.

---

## Key capabilities

| Capability | Implementation |
|---|---|
| Real market data capture | Live REST snapshot + WebSocket depth-diff/trade capture from Binance's public endpoints (no API key required) |
| Data quality validation | Sequence-gap, duplicate, timestamp-monotonicity, and clock-skew checks with a generated `DataQualityReport` |
| Order-book reconstruction | Snapshot + diff replay per Binance's documented bootstrap procedure, with strict sequence-chain validation |
| Systematic signal generation | 55 candidates from a bounded feature × window × normalization sweep, plus a synthetic known-null for calibration — every candidate logged, including failures |
| Event-aware backtesting | Explicit signal/execution/exit timestamps; fills resolved against the next real price tick, never a price that predates its own availability |
| Leakage prevention | Causal-only feature primitives + a reusable no-lookahead checker, proven to catch both an obvious and a subtle (centered-window) leakage bug |
| Statistical audit | Deflated Sharpe Ratio and CSCV/Probability of Backtest Overfitting implemented from their published derivations, plus Bonferroni/BH-FDR as a cross-check |
| Cost & impact modeling | Realized-spread transaction costs + a square-root market impact model with an explicit 1×/2×/3× sensitivity sweep |
| Regime-conditional stability | Volatility/liquidity bucket classification and per-regime performance stats |
| Reproducible experiment protocol | A mechanically enforced explore → freeze → audit → final-OOS state machine — the final holdout is provably touched exactly once |
| Survivor funnel reporting | Cumulative gate-by-gate counts plus a characterization of what distinguishes survivors from failures |
| Local dashboard | Streamlit app rendering the precomputed survivor funnel report and experiment registry — no live data, no network calls |

---

## Results so far (honest numbers, not a sales pitch)

| Metric | Value |
|---|---|
| Registered candidate signals | **55** (54 systematically generated + 1 synthetic known-null) |
| Candidates that survived DSR (DSR > 0.5) | **0 / 55** |
| Candidates that survived DSR + realistic costs | **0 / 55** |
| Candidates that survived every gate (final survivors) | **0 / 55** |
| Example: gross vs. net win rate after real Binance fees + spread | 33.9% → **0%** |
| Automated tests | **219 passing**, 0 skipped, 0 fabricated |
| Lint / type checks | `ruff check .` clean, `mypy src/` clean |
| CI environments verified | Python 3.11, 3.12 (and 3.13 locally), native + Docker |
| Real bugs found & fixed during development | 6 (see [below](#real-bugs-found-and-fixed)) |
| Performance optimization (profiling-driven) | 21% faster LOB top-of-book extraction (52.6ms → 41.4ms/run, measured before/after) |

**Why zero survivors is the correct result, not a failure**: every number
above comes from a single ~45-second BTCUSDT verification capture (see
[Evaluation methodology & limitations](#evaluation-methodology--limitations)).
With that little data, DSR and PBO have almost no statistical power, so a
near-zero survivor count is exactly what honest statistics should produce
— fabricating a better-looking result would defeat the entire purpose of
the project. The pipeline itself is fully built and verified end-to-end;
what's pending is the multi-day capture the research design calls for.

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11+ | Modern typing (`StrEnum`, structural pattern matching), tested on 3.11 & 3.12 |
| Dataframes | [Polars](https://pola.rs/) | Fast, lazy-evaluation-capable dataframe engine for tick-scale LOB data |
| Interchange | [PyArrow](https://arrow.apache.org/) | Columnar Parquet I/O |
| Storage | Partitioned Parquet + [DuckDB](https://duckdb.org/) catalog | Zero-server columnar storage, queryable directly with SQL |
| Statistics | [SciPy](https://scipy.org/) (normal-distribution primitives only) | DSR/PBO/multiple-testing corrections are implemented from their derivations, not imported wholesale |
| Config | `pydantic` + `pydantic-settings` + YAML | Typed configuration with environment-variable overrides, no secrets in YAML |
| Networking | `httpx` (REST), `websockets` (streaming) | Binance's public market-data endpoints, no API key required |
| Logging | `structlog` | Structured, JSON-renderable logs |
| Dashboard (optional) | `streamlit` | Reads only `reports/` + `experiments/`, no live capability |
| Testing | `pytest`, `pytest-asyncio`, `pytest-cov` | 219 tests, fully deterministic (all randomness seeded) |
| Quality gates | `ruff`, `mypy`, `black` | Lint, static typing, formatting |
| Packaging | `Docker`, `docker-compose` | Reproducible container build, verified to run the full suite green |
| CI | GitHub Actions (`ubuntu-latest`) | Python 3.11 + 3.12 matrix, pip-cached, no secrets, no paid services |

---

## System architecture

```mermaid
flowchart TD
    A["Binance public REST snapshot<br/>+ WebSocket depth/trade streams"] --> B["Raw capture<br/>append-only Parquet"]
    B --> C["Data quality validation<br/>gaps · duplicates · clock skew"]
    C --> D["Storage layer<br/>Parquet partitions + DuckDB catalog"]
    D --> E["LOB reconstruction<br/>snapshot + diff replay"]
    E --> F["Feature engine<br/>orderbook · orderflow · liquidity<br/>volatility · toxicity · temporal"]
    F --> G["Signal generation<br/>systematic candidate registry"]
    G --> H["Event-aware backtest engine<br/>purged + embargoed walk-forward CV"]
    H --> I["Statistical audit<br/>DSR · CSCV/PBO · Bonferroni/BH-FDR"]
    H --> J["Cost & impact layer<br/>fees · spread · square-root impact"]
    I --> K["Regime-conditional stability<br/>vol/liquidity buckets"]
    J --> K
    K --> L["Survivor / failure funnel"]
    L --> M["Reporting<br/>Markdown report + Streamlit dashboard"]

    style L fill:#2d6a4f,color:#fff
    style M fill:#1b4332,color:#fff
```

The statistical audit and the cost/impact layer run as **two independent
branches** off the same backtest output, so the survivor funnel can
distinguish *why* a candidate died: statistically indistinguishable from
noise (fails DSR) versus real but untradeable after realistic costs
(fails the cost gate). Collapsing these into one sequential filter would
hide that distinction.

---

## End-to-end data pipeline

The storage layer is a medallion-style Parquet lake, partitioned by
`symbol` / `date` / `hour`, queried directly by DuckDB — no database
server, no ingestion service:

```mermaid
flowchart LR
    raw["raw/<br/>immutable capture"] --> clean["clean/<br/>validated & deduped"]
    clean --> lob["lob/<br/>reconstructed book state"]
    lob --> features["features/<br/>versioned feature frames"]
    features --> signals["signals/<br/>per-candidate signal series"]
    signals --> experiments["experiments/<br/>experiment_id records"]
    experiments --> results["results/<br/>phase-gated outputs"]
```

Each layer is a real directory under `data/<layer>/symbol=<SYM>/date=<YYYY-MM-DD>/...`
(see `signal_noise.data.storage`); `feature_version` partitioning under
`features/` means an old experiment record can always point back at the
exact feature definition it used, even after features are revised.

---

## Data model

There is no SQL database in this project — the "schema" is a set of typed
Pydantic models and dataclasses that flow through the pipeline and get
persisted as Parquet/JSONL records. The relationships:

```mermaid
classDiagram
    class DepthSnapshot {
        +str symbol
        +int last_update_id
        +list~tuple~ bids
        +list~tuple~ asks
        +int captured_at_ms
    }
    class DepthDiff {
        +str symbol
        +int event_time_ms
        +int first_update_id
        +int final_update_id
        +list~tuple~ bids
        +list~tuple~ asks
    }
    class Trade {
        +str symbol
        +int trade_id
        +float price
        +float quantity
        +bool is_buyer_maker
    }
    class CandidateSignal {
        +str family
        +str feature_fn
        +dict params
        +str transform
        +bool is_synthetic_null
        +signal_id()
    }
    class CandidateResult {
        +str signal_id
        +int n_trades
        +float gross_sharpe
        +float dsr
        +bool survives_dsr
        +float net_sharpe_after_costs
        +bool survives_costs
        +bool survives_regime_stability
    }
    class ExperimentRecord {
        +str phase
        +dict params
        +dict results
        +str git_commit
    }

    DepthSnapshot --> DepthDiff : bootstraps replay
    DepthDiff --> CandidateSignal : reconstructed book feeds
    Trade --> CandidateSignal : trade tape feeds
    CandidateSignal --> CandidateResult : backtested into
    CandidateResult --> ExperimentRecord : logged as
```

- `DepthSnapshot` / `DepthDiff` / `Trade` — `signal_noise.data.schema`, the captured-data schemas
- `CandidateSignal` — `signal_noise.signals.registry`, one entry per systematically generated candidate; `signal_id` is a deterministic SHA-256 hash of its identifying fields, so regenerating the same sweep always produces the same IDs
- `CandidateResult` — `signal_noise.reporting.survivor_funnel`, one candidate's full audit trail, gate by gate
- `ExperimentRecord` — `signal_noise.experiments.tracker`, an append-only log of every pipeline run (phase, params, results, git commit)

---

## Statistical audit methodology

Two published, peer-reviewed methods, implemented from their derivations
(not imported wholesale) and unit-tested against hand-computable
reference cases:

**Deflated Sharpe Ratio** (Bailey & López de Prado, 2012/2014) —
`signal_noise.statistics.dsr`. Corrects a Sharpe-ratio significance test
for (1) non-normal returns via skewness/kurtosis adjustment, and (2) the
expected maximum Sharpe ratio that *N* independent trials would produce
under a null of zero true skill — so a candidate is only credited for
beating what pure multiple-testing luck already predicts. `scipy.stats.norm`
is used only as the standard-normal CDF/PPF primitive.

**CSCV / Probability of Backtest Overfitting** (Bailey, Borwein, López de
Prado & Zhu, 2014) — `signal_noise.statistics.cscv_pbo`. Splits the return
history into blocks, enumerates every way to split them into in-sample vs.
out-of-sample halves, and measures how often "the best in-sample
strategy" would have handed you a below-median out-of-sample strategy.
Verified on synthetic ground truth: a pure-noise strategy set gives
PBO ≈ 0.5 (no predictive power, as theory requires); a strategy set with
one genuinely skillful strategy gives PBO < 0.2.

**Bonferroni / Benjamini-Hochberg FDR** —
`signal_noise.statistics.multiple_testing`, a textbook p-value correction
cross-check reported alongside DSR/PBO, not a replacement for them.

Full derivations and documented assumptions: [`docs/dsr.md`](docs/dsr.md),
[`docs/pbo.md`](docs/pbo.md).

---

## Survivor funnel workflow

Each candidate is evaluated through cumulative gates — a candidate only
counts toward a later gate if it also cleared every earlier one
(`signal_noise.reporting.survivor_funnel.build_survivor_funnel`):

```mermaid
flowchart TD
    A["55 registered candidates<br/>54 real + 1 synthetic null"] --> B{"Produced at least<br/>one trade?"}
    B -- No --> X1["Excluded — no signal"]
    B -- Yes --> C{"DSR > 0.5?"}
    C -- No --> X2["Rejected — statistically<br/>indistinguishable from noise"]
    C -- Yes --> D{"Net return after<br/>real costs > 0?"}
    D -- No --> X3["Rejected — real but<br/>untradeable after costs"]
    D -- Yes --> E{"Stable across<br/>vol/liquidity regimes?"}
    E -- No --> X4["Rejected — regime-dependent"]
    E -- Yes --> F["Survivor"]

    style F fill:#2d6a4f,color:#fff
    style X2 fill:#7f1d1d,color:#fff
    style X3 fill:#7f1d1d,color:#fff
    style X4 fill:#7f1d1d,color:#fff
```

Run it yourself against real captured data with:

```bash
python scripts/run_survivor_analysis.py
```

which writes `reports/survivor_funnel.md` — the exact source of every
number in the [Results](#results-so-far-honest-numbers-not-a-sales-pitch)
table above.

---

## Experiment protocol: explore → freeze → audit → final OOS

To guarantee the final out-of-sample holdout is never touched more than
once, or before methodology is actually frozen, the discipline is
enforced *mechanically* by `signal_noise.experiments.protocol.ExperimentProtocol`,
not left as a convention someone has to remember:

```mermaid
stateDiagram-v2
    [*] --> Explore
    Explore --> Freeze : freeze(git_commit)
    Freeze --> Audit : run_audit()
    Audit --> FinalOOS : run_final_oos()
    FinalOOS --> [*]

    note right of Freeze
        Requires a real git commit hash.
        Can only be called once.
    end note
    note right of FinalOOS
        The holdout is touched
        exactly once, ever.
    end note
```

Calling `run_final_oos()` a second time, or `run_audit()` before
`freeze()`, raises `ProtocolViolation` — verified by dedicated tests, and
by a real dry-run against the repository's own git history. Full
rationale: [`docs/experiment_protocol.md`](docs/experiment_protocol.md).

---

## Dashboard walkthrough

`dashboard/app.py`, run locally with `streamlit run dashboard/app.py`, is
a **read-only** view over precomputed results — no live data, no exchange
calls, no database:

| Section | What it shows |
|---|---|
| **Survivor funnel report** | Renders `reports/survivor_funnel.md` directly — the real funnel counts and survivor characteristics from the latest pipeline run |
| **Experiment registry** | Reads `experiments/experiment_registry.jsonl` (written by `ExperimentTracker`) as a table; shows a clear empty state if nothing has been logged yet |
| **Other reports** | Any additional `*.md` files in `reports/`, each in its own collapsible section |

Verified running for real (not just claimed): started the server locally,
confirmed a 200 response, and read back the rendered page in a browser —
it correctly displayed the actual survivor funnel numbers and a correct
empty-state message where no data existed yet.

There is **no hosted deployment** of this dashboard — it is intentionally
local-only, since it has no live capability to expose and standing up
hosting for a static-results viewer would add infrastructure without
adding value.

---

## KPIs / metrics summary

| KPI | Value | Source |
|---|---|---|
| Candidate signals in registry | 55 | `signal_noise.signals.generator.generate_full_registry()` |
| Survivor rate | 0% (0/55) | `reports/survivor_funnel.md` |
| DSR pass threshold used | DSR > 0.5 | `scripts/run_survivor_analysis.py` |
| Test suite size | 219 tests | `pytest -q` |
| Test suite runtime | ~5 seconds | measured locally and in CI |
| CI job runtime | well under 1 minute | `.github/workflows/ci.yml` |
| Dependency install time (lightweight) | ~7 seconds | after splitting dashboard/ML extras out of core deps |
| LOB top-of-book extraction speedup | 21% (52.6ms → 41.4ms/run) | `docs/profiling.md`, measured before/after with `cProfile` |
| Real bugs found & fixed | 6 | see below |

---

## Evaluation methodology & limitations

Every simplification in this project is documented explicitly rather than
left implicit — see [`docs/limitations.md`](docs/limitations.md) for the
complete list. The headline ones:

- **Only short verification captures exist so far** (30s–120s BTCUSDT
  windows). The multi-day capture the research design calls for has not
  been run yet — every result in this repository is a *plumbing-
  verification* run, explicitly labeled as such everywhere it appears,
  not the final research finding. See [`docs/data.md`](docs/data.md).
- **DSR/PBO assume independent trials.** Systematically generated
  candidates share underlying features and overlapping windows, so the
  multiple-testing correction as implemented likely *understates* the
  true penalty — a conservative-in-the-wrong-direction limitation, stated
  plainly rather than hidden.
- **The market-impact coefficient is a deliberately uncalibrated
  placeholder**, swept across a 1×/2×/3× sensitivity range rather than
  trusted as a single point estimate. See
  [`docs/impact_model.md`](docs/impact_model.md).
- **True queue position, hidden/iceberg liquidity, and other
  participants' latency cannot be reconstructed** from Binance's public
  depth-diff stream — a hard data limitation, not an engineering gap.

---

## Real bugs found and fixed

Not glossed over — each was caught by actually running code against real
data or a real environment, not assumed away:

1. **Capture-order bug** — the REST snapshot was fetched *before* opening
   the WebSocket connection, so the handshake latency silently dropped
   real exchange updates. LOB replay immediately caught this as a
   `SequenceGapError` on the very first real capture. Fixed by reordering.
2. **Toxicity metric bug** — `order_flow_toxicity` summed `|signed
   volume|` per trade (always equal to total volume, so it always
   returned exactly 1.0) instead of the absolute value of *net* signed
   volume. Caught by a unit test with deliberately balanced trades.
3. **Column-mismatch bug** — the candidate registry swept `levels=5` for
   some candidates, but the integration script only reconstructed 3
   book levels, raising `ColumnNotFoundError` on the very first real
   end-to-end run.
4. **Misleading error ordering** — the experiment protocol's "touched
   twice" guard fired the wrong error message because a phase check ran
   before the touched-once check; caught by manually dry-running the
   protocol against real repo state.
5. **Type/environment bug** — `mypy` pinned to Python 3.11 rejected
   Python 3.12's own numpy stubs when run under 3.12 — an environment
   mismatch, fixed by letting mypy auto-detect the running interpreter.
6. **Performance bug** — `LOBState.top_levels()` fully sorted the entire
   ~1000-level order book on every single diff event just to read off the
   top 3–5 levels (79% of total profiled runtime). Fixed with
   `heapq.nlargest`/`nsmallest`; verified a real 21% wall-clock
   improvement, not an estimate.

---

## Deployment

This project has **no live hosted deployment** — it's a research/analysis
pipeline and a local dashboard, not a web service. What's actually built
and verified:

- **Docker**: `docker build -t signal-noise .` packages the full test
  suite into a container; `docker run signal-noise` runs all 219 tests
  and exits 0. `docker-compose.yml` mounts `data/`, `reports/`, and
  `experiments/` as volumes for local iteration.
- **CI**: GitHub Actions on `ubuntu-latest` (Python 3.11 & 3.12), zero
  secrets, zero external services — see [Testing & CI](#testing--ci).
- **Dashboard**: run locally via `streamlit run dashboard/app.py`; not
  deployed to any hosting provider, by design (see
  [Dashboard walkthrough](#dashboard-walkthrough)).

If you want to actually host the dashboard, `dashboard/app.py` has no
database dependency and no secrets to configure — it reads two local
directories — so it would deploy to any static-friendly Streamlit host
with zero backend changes. That has not been done here because there is
no live capability the hosted version would add over running it locally.

---

## Local setup

Requires Python 3.11+ (tested on 3.11 and 3.12). No external services, no
API keys, and no paid infrastructure are needed to run the test suite.

```bash
git clone https://github.com/Tisha1169/Signal-or-Noise.git
cd Signal-or-Noise

pip install -e ".[dev]"
make ci          # ruff + mypy + pytest -- exactly what CI runs
# or, individually:
pytest           # just the tests
```

`pip install -e ".[dev]"` installs only what the test suite actually
imports (~10 lightweight packages, a few seconds to install) — it does
**not** pull in Streamlit, Plotly, scikit-learn, or statsmodels. Those are
separate optional extras, needed only for the dashboard or future ML
work, and are never installed by CI:

```bash
pip install -e ".[dashboard]"   # to run: streamlit run dashboard/app.py
pip install -e ".[ml]"          # reserved for a future ML baseline; unused so far
```

To capture live market data (not required for tests):

```bash
python -m signal_noise.data.binance_capture --symbol BTCUSDT --duration 30
```

To run the full survivor-funnel pipeline against captured data:

```bash
python scripts/run_survivor_analysis.py
```

Or with Docker:

```bash
docker build -t signal-noise .
docker run --rm signal-noise      # runs the full test suite
```

---

## Security & secrets handling

- **No API key is required anywhere in this project.** Binance's public
  market-data REST/WebSocket endpoints need no authentication.
- **No secrets are committed.** `.env.example` documents the only
  environment variables the project reads (`SIGNAL_NOISE_DATA_ROOT`,
  `SIGNAL_NOISE_LOG_LEVEL`, and optional unused `BINANCE_API_KEY`/`SECRET`
  placeholders for a future authenticated-endpoint need); `.env` itself is
  git-ignored.
- **CI has zero secrets configured** — every step (`ruff`, `mypy`,
  `pytest`) runs against local code and synthetic/seeded test fixtures.
- **All test randomness is seeded** (`np.random.default_rng(<fixed seed>)`
  everywhere it's used) — the suite is fully deterministic, not
  occasionally-flaky.
- **Captured market data is never committed** — `data/` is git-ignored
  except for a `README.md` documenting the layout; regenerate it locally
  with the capture command above.

---

## Testing & CI

`.github/workflows/ci.yml` runs on every push/PR to `main`, on GitHub's
standard hosted `ubuntu-latest` runners (Python 3.11 and 3.12 matrix),
with pip caching, a 15-minute timeout guard, and concurrency cancellation
for superseded runs — no secrets, no external network calls, no paid
infrastructure:

```
pip install -e ".[dev]"
ruff check .
mypy src/
pytest -v
```

`make ci` reproduces this exact sequence locally. Verified green on three
independently-built environments (Python 3.11, 3.12, 3.13) and inside a
clean Docker container — every time, from a fresh install.

**If a workflow run fails immediately with a message about the GitHub
account being locked or restricted for billing reasons**, that is a
GitHub account/billing-plan issue, not a problem with this repository's
code, tests, or CI configuration — no YAML or code change can fix it. It
must be resolved in the account's own GitHub billing settings; once
cleared, re-running the workflow (no code changes needed) picks up from a
clean, already-verified-passing state.

No test in this suite has ever been deleted, skipped, weakened, or faked
to make CI pass — every one of the 219 tests exercises real logic against
either real captured data or a clearly-labeled synthetic/seeded case.

---

## Repository structure

```
configs/        Typed YAML configuration (data, backtest, costs, experiments, regimes)
src/signal_noise/
  data/         Capture, validation, storage
  lob/          Order-book reconstruction
  features/     Order-book / order-flow / liquidity / volatility / toxicity / temporal features
  signals/      Candidate registry + systematic generator
  backtest/     Event-aware backtest engine, purged/embargoed CV, leakage checks
  statistics/   DSR, CSCV/PBO, multiple-testing corrections
  costs/        Transaction costs, market impact
  regimes/      Vol/liquidity bucket stability
  experiments/  Experiment tracker + explore/freeze/audit/final-OOS protocol
  reporting/    Survivor funnel
tests/          Mirrors src/signal_noise/ layout, 219 tests
docs/           Methodology, data, leakage, DSR, PBO, impact model, limitations, profiling, interview prep
scripts/        run_survivor_analysis.py -- the real end-to-end pipeline entry point
experiments/    experiment_registry.jsonl (generated, not committed)
reports/        Generated survivor funnel report (generated, not committed)
dashboard/      Local-only Streamlit app over reports/ + experiments/
```

---

## Screenshots

No screenshots exist in the repository yet — rather than inventing images,
here's the recommended set to capture (see
[`docs/screenshots/README.md`](docs/screenshots/README.md) for exact
instructions):

| Placeholder | What it will show |
|---|---|
| `docs/screenshots/dashboard-survivor-funnel.png` | Dashboard rendering the real survivor funnel report |
| `docs/screenshots/dashboard-experiment-registry.png` | Dashboard's experiment registry table |
| `docs/screenshots/cli-capture-run.png` | A real terminal capture run against Binance |
| `docs/screenshots/cli-test-run.png` | `make ci` passing end to end |

---

## Project roadmap

All 14 planned phases are implemented, tested, and verified — this table
is the actual build history, not an aspirational plan:

| Phase | Deliverable | Gate | Status |
|---|---|---|---|
| 1 | Architecture + scaffolding | `pytest` green on skeleton tests | ✅ done |
| 2 | Capture, validation, storage | Quality report on real capture | ✅ done — multi-day capture itself remains the tracked data gap |
| 3 | LOB reconstruction | Reconstruction tests pass; limitations documented | ✅ done — found & fixed a real capture-order bug |
| 4 | Feature engine | Every feature has a leakage test | ✅ done |
| 5 | Signal generation framework | Registry logs all candidates, incl. a known-null | ✅ done — 55 real candidates registered |
| 6 | Backtest engine | Leakage suite catches a deliberately-leaky signal | ✅ done |
| 7 | Deflated Sharpe Ratio | Matches hand-computed reference cases | ✅ done |
| 8 | CSCV / PBO | Behaves as theory predicts on synthetic overfitting | ✅ done |
| 9 | Costs + market impact | Survivor count computed under 1×/2×/3× cost scenarios | ✅ done |
| 10 | Regime analysis | Regime-conditional survivor counts computed | ✅ done |
| 11 | Experiment protocol | Freeze git-tagged before holdout is touched | ✅ done — enforced mechanically, not by convention |
| 12 | Survivor analysis | Funnel traces to real experiment records | ✅ done — 0/55 survive on current data |
| 13 | Docs + dashboard | Dashboard reads only precomputed results | ✅ done — verified live in a browser |
| 14 | Testing, benchmarking, profiling | `make ci` green everywhere | ✅ done — 219/219, ruff clean, mypy clean, Docker green |

---

## Future improvements

- **Run the actual multi-day capture** this research design requires —
  the single deliberate, tracked gap behind every "0/55 survive" number
  so far (see [`docs/data.md`](docs/data.md)).
- **Calibrate the market-impact coefficient** against real trade/depth
  data once the multi-day capture exists (see
  [`docs/impact_model.md`](docs/impact_model.md)).
- **Account for candidate correlation** in DSR/PBO's trial-independence
  assumption, which currently likely understates the true multiple-
  testing penalty.
- **Exercise the regime-stability analysis against genuine regime
  diversity** — a 45-second capture never leaves a single volatility/
  liquidity bucket.
- **A C++ extension is explicitly not planned** unless future profiling
  at real data volume identifies a bottleneck a Python-level fix can't
  address — see [`docs/profiling.md`](docs/profiling.md) for the
  evidence-based reasoning behind that decision so far.

---

## License

MIT — see [`LICENSE`](LICENSE).
