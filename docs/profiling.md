# Profiling report: C++ go/no-go

Per Section 9 of the project design, a C++ extension is only justified if
profiling shows a real bottleneck at real data volume. This document
records the actual profiling run behind that decision -- not an assumed
conclusion.

## Method

`cProfile` over the full per-event pipeline (LOB replay -> book-frame
construction -> every feature family) run 50 times against the real
Phase 3/6 BTCUSDT capture (439 replayed diffs, 2715 trades), using
`pstats` sorted by cumulative time. Wall-clock timing was measured
separately (without profiler overhead) for the reported per-event figure.

## Finding: a real, fixed bottleneck

The initial profile showed **79% of total runtime** (4.24s of 5.36s over
50 runs) inside `LOBState.top_levels()`'s `sorted()` calls -- a full sort
of the entire book (up to ~1000 levels per side, from Binance's REST
snapshot depth) on *every single diff event*, just to read off the top
3-5 levels.

This was a real, fixable inefficiency, not a case for C++: `top_levels`
was rewritten to use `heapq.nlargest`/`heapq.nsmallest` (O(book_size log n)
instead of O(book_size log book_size)) since only a handful of top levels
are ever needed. Verified: all 12 LOB reconstruction tests still pass
after the change, and wall-clock time per pipeline run dropped from
**52.64ms to 41.44ms** (a real 21% improvement measured before/after, not
estimated) -- **93.76 microseconds per diff event** end-to-end (LOB
replay + book-frame assembly + every implemented feature family).

## Conclusion: no C++ extension is justified

At ~94 microseconds per event in pure Python/Polars, processing a full
trading day of Binance BTCUSDT depth updates (on the order of low
millions of events/day) would take on the order of one to a few minutes
of single-threaded compute per symbol-day -- well within what a research
pipeline can tolerate, and parallelizable trivially across symbol-days if
it ever weren't.

**No profiling has identified a bottleneck that Python-level fixes
(as demonstrated above) cannot address.** Per Section 9's explicit
trigger condition, a C++ matching engine or feature-computation extension
is therefore NOT built. This conclusion will be revisited if/when the
multi-day capture (see `docs/data.md`, `docs/limitations.md`) is in hand
and full-scale profiling at that volume says otherwise.
