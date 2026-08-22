"""Point-in-time limit-order-book reconstruction via Binance's documented
snapshot + diff-depth replay procedure:
https://binance-docs.github.io/apidocs/spot/en/#how-to-manage-a-local-order-book-correctly

Procedure:
  1. Buffer diff events while fetching a REST snapshot (handled by the
     capture layer; here we assume both are already available).
  2. Discard any diff where `final_update_id` <= `snapshot.last_update_id`.
  3. The first diff applied must satisfy
     `first_update_id <= snapshot.last_update_id + 1 <= final_update_id`.
  4. Every subsequent diff's `first_update_id` must equal the previous
     diff's `final_update_id + 1` (a sequence gap invalidates the book from
     that point on and must be re-bootstrapped from a fresh snapshot).

See docs/data.md for what this reconstruction fundamentally cannot recover:
true queue position, hidden/iceberg liquidity, and other participants'
latency.
"""

from __future__ import annotations

import heapq
from collections.abc import Iterator
from dataclasses import dataclass, field

from signal_noise.data.schema import DepthDiff, DepthSnapshot


class SequenceGapError(RuntimeError):
    """Raised when a diff does not chain from the previously applied update,
    meaning the book must be re-bootstrapped from a fresh snapshot."""


@dataclass
class LOBState:
    """Point-in-time order-book state: price -> resting quantity. A
    quantity of 0 in an update means the level is removed, never that a
    zero-size resting order exists."""

    bids: dict[float, float] = field(default_factory=dict)
    asks: dict[float, float] = field(default_factory=dict)
    last_update_id: int = 0
    event_time_ms: int = 0

    def best_bid(self) -> float | None:
        return max(self.bids) if self.bids else None

    def best_ask(self) -> float | None:
        return min(self.asks) if self.asks else None

    def mid_price(self) -> float | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return (bb + ba) / 2.0

    def spread(self) -> float | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return ba - bb

    def top_levels(self, n: int) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
        """Top `n` bid levels (descending by price) and ask levels (ascending).

        Uses heapq.nlargest/nsmallest (O(book_size * log n)) rather than a
        full sort of the book (O(book_size * log book_size)) -- with a
        real ~1000-level Binance snapshot and n typically 3-5, this is the
        difference between comparing against a heap of size n and fully
        ordering a thousand items just to keep the first few.
        """
        top_bids = heapq.nlargest(n, self.bids.items(), key=lambda kv: kv[0])
        top_asks = heapq.nsmallest(n, self.asks.items(), key=lambda kv: kv[0])
        return top_bids, top_asks

    def copy(self) -> LOBState:
        return LOBState(
            bids=dict(self.bids),
            asks=dict(self.asks),
            last_update_id=self.last_update_id,
            event_time_ms=self.event_time_ms,
        )


def bootstrap(snapshot: DepthSnapshot) -> LOBState:
    """Build the initial book state from a REST snapshot."""
    return LOBState(
        bids={p: q for p, q in snapshot.bids if q > 0},
        asks={p: q for p, q in snapshot.asks if q > 0},
        last_update_id=snapshot.last_update_id,
        event_time_ms=0,
    )


def _apply_levels(book: dict[float, float], levels: list[tuple[float, float]]) -> None:
    for price, qty in levels:
        if qty == 0:
            book.pop(price, None)
        else:
            book[price] = qty


def apply_diff(state: LOBState, diff: DepthDiff, *, in_place: bool = False) -> LOBState:
    """Apply one diff on top of `state`, returning the new state. Raises
    SequenceGapError if `diff` does not chain from `state.last_update_id`."""
    if diff.first_update_id != state.last_update_id + 1:
        raise SequenceGapError(
            f"expected first_update_id={state.last_update_id + 1}, "
            f"got {diff.first_update_id} (final_update_id={diff.final_update_id})"
        )

    new_state = state if in_place else state.copy()
    _apply_levels(new_state.bids, diff.bids)
    _apply_levels(new_state.asks, diff.asks)
    new_state.last_update_id = diff.final_update_id
    new_state.event_time_ms = diff.event_time_ms
    return new_state


def replay(
    snapshot: DepthSnapshot, diffs: list[DepthDiff]
) -> Iterator[tuple[DepthDiff, LOBState]]:
    """Replay a sequence of diffs on top of a snapshot, yielding
    (diff, state_after_applying_diff) for every diff actually applied.

    Diffs fully covered by the snapshot are skipped. The first applied diff
    must straddle the snapshot's last_update_id per Binance's documented
    bootstrap rule; if it does not, or if a later diff has a sequence gap,
    SequenceGapError is raised so the caller can re-bootstrap.
    """
    ordered = sorted(diffs, key=lambda d: d.first_update_id)
    relevant = [d for d in ordered if d.final_update_id > snapshot.last_update_id]
    if not relevant:
        return

    first = relevant[0]
    if not (first.first_update_id <= snapshot.last_update_id + 1 <= first.final_update_id):
        raise SequenceGapError(
            f"first relevant diff [{first.first_update_id}, {first.final_update_id}] "
            f"does not straddle snapshot.last_update_id={snapshot.last_update_id}"
        )

    state = bootstrap(snapshot)
    state.last_update_id = first.first_update_id - 1  # so apply_diff's chain check passes
    for diff in relevant:
        state = apply_diff(state, diff)
        yield diff, state
