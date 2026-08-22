# Leakage prevention

Leakage -- a feature, signal, or backtest fill depending on information
that would not actually have been available at decision time -- is the
single most common way a backtest lies. This project addresses it at
three separate layers, deliberately redundant with each other.

## Layer 1: causal primitives (`signal_noise.features.temporal`)

Every feature in `signal_noise.features.*` is built on `temporal.py`'s
`lag`, `rolling_mean`, `rolling_std`, `rolling_sum`, `diff`, and
`log_returns` -- all strictly trailing (never centered, never a negative
lag). This makes leakage structural: a feature built from these primitives
cannot look ahead unless someone bypasses them entirely.

## Layer 2: truncation-invariance tests

Every feature and every signal-computing function has a test proving that
truncating the input frame after row t does not change row t's already-
computed value. If it did, row t's value must have depended on a row after
it. `signal_noise.backtest.leakage_checks.check_no_lookahead` generalizes
this into a reusable checker for any candidate signal, not just the
built-in feature functions.

**Proof this actually catches bugs, not just passes by construction**:
`tests/backtest/test_leakage_checks.py` runs `check_no_lookahead` against
two deliberately broken functions and confirms both are caught:

1. A signal that directly shifts in the *next* row's price
   (`frame["price"].shift(-1)`) -- an obvious bug.
2. A *centered* rolling window (`rolling_mean(window_size=3, center=True)`)
   -- a subtler bug, since it still looks like a rolling mean and would
   pass casual review.

## Layer 3: event-aware backtest fills

`signal_noise.backtest.engine.run_event_aware_backtest` resolves every
entry and exit fill against the first price tick at or after the required
execution/exit timestamp (`_price_at_or_after`, a forward-only bisect
search). A fill can never use a price that existed before it was
achievable, even if the signal and price data happen to share a
timestamp column.

## A leakage bug this project actually found and fixed

Phase 3's LOB reconstruction surfaced a real leakage-adjacent bug in the
*capture* layer, not the feature layer: `binance_capture.capture()`
originally fetched the REST snapshot before opening the WebSocket
connection, leaving a gap during which real exchange updates were lost.
Replaying that capture through `signal_noise.lob.reconstruction.replay`
immediately raised `SequenceGapError` -- the reconstruction couldn't
bootstrap because the snapshot's `last_update_id` didn't straddle any
observed diff. This wasn't a look-ahead bug (no future information was
used) but it is the same *class* of problem: an implicit assumption about
data availability/ordering that silent code would not have caught. See
`docs/data.md` for the full writeup and the fix.
