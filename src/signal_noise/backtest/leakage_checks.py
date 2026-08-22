"""Generic no-lookahead verification: proves a signal-computing function's
output at row t is unaffected by rows after t, by recomputing it on
truncated prefixes of the input frame and comparing. This generalizes the
per-feature truncation-invariance tests from Phase 4 into a reusable check
that any candidate signal's construction can be run through before it's
trusted in a backtest.
"""

from __future__ import annotations

from collections.abc import Callable

import polars as pl


class LeakageError(RuntimeError):
    """Raised when a signal-computing function's output changes at some row
    after the input frame is truncated past that row -- proof the original
    output depended on data that would not have been available at time t."""


def _is_null(value: float | None) -> bool:
    return value is None or (isinstance(value, float) and value != value)


def check_no_lookahead(
    compute_fn: Callable[[pl.DataFrame], pl.Series],
    frame: pl.DataFrame,
    *,
    cutoffs: list[int] | None = None,
    atol: float = 1e-9,
) -> None:
    """Raise LeakageError if `compute_fn(frame)` disagrees with
    `compute_fn(frame[:cutoff])` at any row index < cutoff, for any cutoff
    in `cutoffs` (default: every possible cutoff, which is exhaustive but
    only practical for small frames -- pass an explicit sample of cutoffs
    for larger ones)."""
    full = compute_fn(frame)
    if len(full) != len(frame):
        raise LeakageError(
            f"compute_fn returned {len(full)} values for a {len(frame)}-row frame"
        )

    if cutoffs is None:
        cutoffs = list(range(1, len(frame) + 1))

    for cutoff in cutoffs:
        truncated = compute_fn(frame[:cutoff])
        for i in range(cutoff):
            full_val, trunc_val = full[i], truncated[i]
            full_null, trunc_null = _is_null(full_val), _is_null(trunc_val)
            if full_null or trunc_null:
                if full_null != trunc_null:
                    raise LeakageError(
                        f"row {i}: null pattern changed under truncation at cutoff="
                        f"{cutoff} (full={full_val!r}, truncated={trunc_val!r}) -- "
                        f"this row's value depends on data after it"
                    )
                continue
            if abs(full_val - trunc_val) > atol:
                raise LeakageError(
                    f"row {i}: value changed under truncation at cutoff={cutoff} "
                    f"(full={full_val!r}, truncated={trunc_val!r}) -- "
                    f"this row's value depends on data after it"
                )


def is_leakage_free(
    compute_fn: Callable[[pl.DataFrame], pl.Series],
    frame: pl.DataFrame,
    *,
    cutoffs: list[int] | None = None,
) -> bool:
    """Boolean convenience wrapper around check_no_lookahead."""
    try:
        check_no_lookahead(compute_fn, frame, cutoffs=cutoffs)
    except LeakageError:
        return False
    return True
