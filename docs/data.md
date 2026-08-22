# Data: source, limitations, and gaps

## Source

All market data is captured live from Binance's public spot market-data
endpoints (no API key required):

- REST bootstrap snapshot: `GET /api/v3/depth`
- WebSocket diff-depth stream: `<symbol>@depth@100ms`
- WebSocket trade stream: `<symbol>@trade`

## Why capture, not backfill

Binance does not offer free, full-granularity historical L2 depth-diff data
beyond what the live WebSocket streams provide. Third-party historical
tick-level LOB archives exist but are not free and are out of scope for this
project. Consequently, the dataset used throughout this project is **captured
in real time**, not backfilled, and the capture window is a genuine project
constraint, not an oversight.

Actual capture window: a 30-second smoke-test capture of BTCUSDT was run on
2026-08-22 (Phase 1 acceptance check) — 1 REST snapshot, 291 depth-diff
events, 2507 trade events, 0 sequence gaps, 0 duplicates, 0 timestamp
violations, max observed clock skew 780ms. This is a Phase 1 connectivity
smoke test, not the research dataset — the real multi-day capture used for
the study happens in Phase 2, and this section will be updated with that
window's actual date range once it is captured and archived.

## What cannot be reconstructed from this data

- **True queue position.** The public depth-diff stream reports aggregated
  size at each price level, not the order in which resting orders were
  placed. Reconstructed LOB state can tell you total size at a level, not
  where a hypothetical order would sit in that level's queue.
- **Hidden / iceberg liquidity.** Only displayed depth is visible. Any
  iceberg or hidden order behavior on Binance is invisible to this capture.
- **Other participants' latency.** We observe our own capture-side receipt
  timestamps, not when other participants observed or acted on the same
  events. Cross-participant latency comparisons are not possible.

## Timezone handling

All timestamps are stored and reasoned about in UTC epoch milliseconds.
Exchange-provided timestamps (`E`, `T`, `lastUpdateId`-adjacent times) are
kept separate from capture-side receipt timestamps (`captured_at_ms`) so that
clock-skew and latency can be measured explicitly rather than assumed away.

## Known gaps

Populated per capture session by `signal_noise.data.quality.build_quality_report`.
See `data/raw/` quality reports for the authoritative, per-session record —
this document summarizes methodology, not specific run results.
