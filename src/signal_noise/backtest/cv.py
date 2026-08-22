"""Purged + embargoed walk-forward cross-validation, following the
methodology in Lopez de Prado's "Advances in Financial Machine Learning":
train sets are always chronologically before their test set (walk-forward,
not shuffled k-fold), a `purge` gap immediately before each test fold
removes training samples whose forward-looking labels/horizons could
overlap the test period, and an `embargo` gap immediately after each test
fold prevents *later* folds from training on samples close enough to that
test period to leak information via serial correlation.

Indices are row/event counts, not wall-clock time -- convert
purge_seconds/embargo_seconds to row counts via the data's actual sampling
rate before calling this (see configs/backtest.yaml for the seconds-based
config; the conversion is the caller's responsibility since sampling rate
is data-dependent).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Split:
    train_idx: list[int]
    test_idx: list[int]


def purged_embargoed_walk_forward_splits(
    n_samples: int,
    n_splits: int,
    purge: int = 0,
    embargo: int = 0,
) -> list[Split]:
    """Split `range(n_samples)` into `n_splits` contiguous, chronologically
    ordered test folds (the first block is reserved as initial training
    data before any test fold begins). For fold i:

      train_idx = indices < (test_start_i - purge), excluding any index
                  embargoed by an earlier fold's test period
      test_idx  = indices in [test_start_i, test_end_i)

    After each fold, the `embargo` indices immediately following its test
    period are marked so that no *subsequent* fold's train set can include
    them.
    """
    if n_splits < 1:
        raise ValueError(f"n_splits must be >= 1, got {n_splits}")
    if purge < 0 or embargo < 0:
        raise ValueError("purge and embargo must be >= 0")

    block_size = n_samples // (n_splits + 1)
    if block_size < 1:
        raise ValueError(
            f"n_samples={n_samples} is too small for n_splits={n_splits} "
            f"(need at least {n_splits + 1} samples)"
        )

    embargoed = [False] * n_samples
    splits: list[Split] = []

    for i in range(1, n_splits + 1):
        test_start = i * block_size
        test_end = test_start + block_size if i < n_splits else n_samples

        train_end = test_start - purge
        if train_end <= 0:
            raise ValueError(
                f"purge={purge} is too large for block_size={block_size} "
                f"(fold {i} has no training data left)"
            )

        train_idx = [j for j in range(train_end) if not embargoed[j]]
        test_idx = list(range(test_start, test_end))
        splits.append(Split(train_idx=train_idx, test_idx=test_idx))

        embargo_end = min(test_end + embargo, n_samples)
        for j in range(test_end, embargo_end):
            embargoed[j] = True

    return splits
