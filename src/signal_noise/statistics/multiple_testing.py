"""Bonferroni and Benjamini-Hochberg (BH-FDR) multiple-testing corrections,
used as a documented cross-check alongside DSR/PBO -- not a replacement for
them. DSR/PBO account for the multiple-testing problem directly in Sharpe-
ratio space (see docs/dsr.md, docs/pbo.md); Bonferroni/BH-FDR are the
textbook corrections applied to each candidate's p-value, included so the
survivor analysis can report both and note where they agree or disagree.
"""

from __future__ import annotations

import numpy as np


def bonferroni_correction(p_values: np.ndarray, family_wise_alpha: float = 0.05) -> np.ndarray:
    """Reject candidate i if p_values[i] <= family_wise_alpha / n_tests.
    Controls the family-wise error rate; conservative by construction."""
    p_values = np.asarray(p_values, dtype=float)
    n_tests = len(p_values)
    if n_tests == 0:
        return np.array([], dtype=bool)
    threshold = family_wise_alpha / n_tests
    return p_values <= threshold


def benjamini_hochberg(p_values: np.ndarray, fdr_q: float = 0.10) -> np.ndarray:
    """Benjamini-Hochberg step-up procedure controlling the false discovery
    rate at `fdr_q`. Returns a boolean array of the same length/order as
    `p_values`, True where the null is rejected."""
    p_values = np.asarray(p_values, dtype=float)
    n_tests = len(p_values)
    if n_tests == 0:
        return np.array([], dtype=bool)

    order = np.argsort(p_values)
    sorted_p = p_values[order]
    ranks = np.arange(1, n_tests + 1)
    thresholds = ranks / n_tests * fdr_q

    below_threshold = sorted_p <= thresholds
    if not np.any(below_threshold):
        return np.zeros(n_tests, dtype=bool)

    # largest rank k where p_(k) <= (k/n) * q; reject all hypotheses with
    # rank <= k (the defining step-up rule).
    max_rank = np.max(np.where(below_threshold)[0]) + 1

    reject_sorted = np.zeros(n_tests, dtype=bool)
    reject_sorted[:max_rank] = True

    reject = np.zeros(n_tests, dtype=bool)
    reject[order] = reject_sorted
    return reject
