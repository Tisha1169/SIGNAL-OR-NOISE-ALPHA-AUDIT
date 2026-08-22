# Interview prep: design decisions and how to defend them

A collection of the non-obvious decisions in this project, framed as
questions an interviewer might actually ask, with the honest answer
(including where the answer is "this is a known limitation").

## "Why build your own backtester instead of using [vectorbt/backtrader/zipline]?"

A generic vectorized backtester applies a returns array to a positions
array in one operation. That's exactly the abstraction that hides
look-ahead bugs: if your signal and your price series are misaligned by
even one row, the vectorized multiply doesn't complain, it just silently
gives you an inflated (or deflated) return. `signal_noise.backtest.engine`
makes signal time, decision time, and execution time three separate,
explicit timestamps, and resolves every fill against the actual next
available price tick (`_price_at_or_after`, a forward-only bisect search)
-- a fill can never use a price that existed before it was achievable, by
construction, not by convention.

## "Why implement DSR/PBO yourself instead of using an existing package?"

Two reasons. First, understanding a method well enough to reimplement it
from its derivation is a much stronger signal of understanding it than
calling a library function -- and this project is explicitly about
catching subtle statistical misuse, so shallow familiarity with the tools
that would catch it isn't good enough. Second, in practice: implementing
from the paper's derivation, then cross-checking against `scipy.stats`
only for the standard-normal CDF/PPF primitive (never for DSR/PBO
themselves), makes every assumption explicit and testable (see
`docs/dsr.md`, `docs/pbo.md`) rather than inherited implicitly from
someone else's library defaults.

## "What's the actual honest result of this project so far?"

Every registered candidate signal tested so far has a DSR of effectively
zero, and the ones with any gross edge lose it entirely to realistic
transaction costs. That is the correct answer given the data available
so far -- a single ~45-second capture has essentially no statistical
power. The project is explicit that this is a plumbing-verification
result (`reports/survivor_funnel.md`, `docs/limitations.md`), not a
research finding, and that the actual research question can't be answered
until the multi-day capture exists. Being honest about that distinction
*is* the answer to "does this candidate show real understanding of
overfitting" -- claiming a false discovery here to look more impressive
would be exactly the failure mode the whole project exists to catch.

## "Walk me through a real bug you found while building this."

Phase 3: replaying the very first real capture through LOB reconstruction
immediately raised `SequenceGapError`. The cause was in the capture layer,
not the reconstruction: `binance_capture.capture()` fetched the REST
snapshot *before* opening the WebSocket connection, so the connection
handshake latency created a gap during which real exchange updates were
silently lost -- the snapshot's `last_update_id` no longer straddled any
observed diff. Binance's own documented bootstrap procedure requires the
opposite order. Fixed by reordering; verified fixed against a fresh
capture (see `docs/data.md`). The mechanism that caught this -- actually
replaying real data through the reconstruction logic, not just unit
testing it against hand-built synthetic fixtures -- is the reason this
class of bug didn't survive into later phases undetected.

A second example, this one a plain logic bug: `order_flow_toxicity`
originally summed `|signed volume|` *per trade* before summing, which is
mathematically always equal to total volume regardless of actual
buy/sell balance -- so the function always returned exactly 1.0. A unit
test with deliberately balanced trades caught it immediately (see Phase 4
commit history); the fix was to take the absolute value of the *net*
signed volume, not the sum of per-trade absolute values.

## "How would you scale this to the real multi-day dataset?"

The Parquet partition layout (`signal_noise.data.storage`) and DuckDB
catalog already assume multi-day, multi-symbol data -- nothing about the
storage design is specific to the short verification captures used so
far. The main change needed is actually running a multi-day capture
(tracked explicitly as a gap in `docs/data.md`), then re-running
`scripts/run_survivor_analysis.py`'s logic (currently a single-file
demonstration) against the full partitioned dataset via the catalog
instead of loading individual Parquet files by hand.

## "Why no deep learning?"

Out of scope by explicit project design (see the README's scope
boundaries), and more substantively: the research question is about
*classical* microstructure signals surviving rigorous statistical
scrutiny, not about maximizing predictive accuracy with a more expressive
model class. A more powerful model would only make the overfitting
problem this project is designed to detect worse, not better -- more
free parameters relative to the same amount of real data.

## "Why is there no C++ anywhere in this codebase?"

Because profiling never showed a bottleneck that Python-level fixes
couldn't address -- see `docs/profiling.md` for the actual cProfile run
that found and fixed a real O(n log n) vs. O(n log k) inefficiency in LOB
top-of-book extraction (a 21% real wall-clock improvement, measured
before/after) using nothing but `heapq` from the standard library. Adding
C++ without a profiling-justified reason would be exactly the kind of
premature, unjustified complexity this project's own design principles
explicitly rule out.
