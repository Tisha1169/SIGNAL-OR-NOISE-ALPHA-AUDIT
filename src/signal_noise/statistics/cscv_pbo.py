"""Combinatorially Symmetric Cross-Validation (CSCV) and the Probability of
Backtest Overfitting (PBO), implemented from Bailey, Borwein, Lopez de
Prado & Zhu, "The Probability of Backtest Overfitting" (2014). Cited, not
reinvented -- see docs/pbo.md for the full derivation and assumptions.

Procedure, given a T-period x N-strategy matrix of returns:

1. Split the T periods into `n_blocks` equal, contiguous, non-overlapping
   blocks.
2. For every way of choosing exactly half the blocks as the "in-sample"
   (IS) set (the complementary half is "out-of-sample", OOS):
     a. Concatenate the IS blocks and find the best-performing strategy
        by some performance metric (default: Sharpe ratio).
     b. Concatenate the OOS blocks, compute every strategy's OOS
        performance, and find the IS-best strategy's *relative rank*
        among all N OOS performances.
     c. Convert that rank to a logit: if the IS-best strategy also ranks
        well OOS, the logit is positive; if it ranks poorly OOS (a sign
        of overfitting -- the IS winner was a fluke), the logit is
        negative or zero.
3. PBO = the fraction of all IS/OOS splits where the logit is <= 0, i.e.
   the fraction of the time selecting "the best in-sample strategy" would
   have handed you a below-median OOS strategy.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from signal_noise.statistics.dsr import sharpe_ratio


@dataclass(frozen=True)
class PBOResult:
    pbo: float
    logits: list[float]
    n_combinations: int


def _split_into_blocks(returns: np.ndarray, n_blocks: int) -> list[np.ndarray]:
    n_periods = returns.shape[0]
    if n_periods % n_blocks != 0:
        raise ValueError(
            f"n_periods={n_periods} must be evenly divisible by n_blocks={n_blocks}"
        )
    block_size = n_periods // n_blocks
    return [returns[i * block_size : (i + 1) * block_size] for i in range(n_blocks)]


def probability_of_backtest_overfitting(
    returns: np.ndarray,
    n_blocks: int = 16,
    performance_fn: Callable[[np.ndarray], float] = sharpe_ratio,
) -> PBOResult:
    """`returns` is a (T, N) array: T time periods, N candidate strategies.
    `n_blocks` must be even and must evenly divide T."""
    returns = np.asarray(returns, dtype=float)
    if returns.ndim != 2:
        raise ValueError("returns must be a 2D (T, N) array")
    n_periods, n_strategies = returns.shape
    if n_strategies < 2:
        raise ValueError("need at least 2 strategies to rank against each other")
    if n_blocks % 2 != 0:
        raise ValueError(f"n_blocks must be even, got {n_blocks}")
    if n_blocks < 2:
        raise ValueError(f"n_blocks must be >= 2, got {n_blocks}")

    blocks = _split_into_blocks(returns, n_blocks)
    half = n_blocks // 2
    all_block_indices = set(range(n_blocks))

    logits: list[float] = []
    for is_combo in itertools.combinations(range(n_blocks), half):
        is_set = set(is_combo)
        oos_set = all_block_indices - is_set

        is_returns = np.concatenate([blocks[i] for i in sorted(is_set)], axis=0)
        oos_returns = np.concatenate([blocks[i] for i in sorted(oos_set)], axis=0)

        is_perf = np.array([performance_fn(is_returns[:, n]) for n in range(n_strategies)])
        oos_perf = np.array([performance_fn(oos_returns[:, n]) for n in range(n_strategies)])

        best_n = int(np.argmax(is_perf))
        # rank in [1, n_strategies], ties broken by averaging (standard PBO treatment)
        rank = float(rankdata(oos_perf)[best_n])
        omega = rank / (n_strategies + 1)
        logit = math.log(omega / (1 - omega))
        logits.append(logit)

    pbo = float(np.mean([logit <= 0 for logit in logits]))
    return PBOResult(pbo=pbo, logits=logits, n_combinations=len(logits))
