import numpy as np

from signal_noise.statistics.multiple_testing import (
    benjamini_hochberg,
    bonferroni_correction,
)


def test_bonferroni_rejects_only_very_small_pvalues():
    p_values = np.array([0.001, 0.01, 0.04, 0.5])
    reject = bonferroni_correction(p_values, family_wise_alpha=0.05)
    # threshold = 0.05/4 = 0.0125 -> only the first two p-values survive
    assert reject.tolist() == [True, True, False, False]


def test_bonferroni_empty_input():
    assert bonferroni_correction(np.array([])).tolist() == []


def test_bonferroni_more_conservative_than_uncorrected_alpha():
    p_values = np.array([0.03, 0.04])
    uncorrected_reject = p_values <= 0.05
    corrected_reject = bonferroni_correction(p_values, family_wise_alpha=0.05)
    assert corrected_reject.sum() <= uncorrected_reject.sum()


def test_bh_rejects_more_than_bonferroni_on_same_input():
    """BH-FDR is less conservative than Bonferroni for the same alpha/q,
    so it should never reject fewer hypotheses on the same input."""
    p_values = np.array([0.001, 0.008, 0.02, 0.03, 0.5, 0.7, 0.9])
    bonferroni_reject = bonferroni_correction(p_values, family_wise_alpha=0.05)
    bh_reject = benjamini_hochberg(p_values, fdr_q=0.05)
    assert bh_reject.sum() >= bonferroni_reject.sum()


def test_bh_hand_computed_example():
    """Classic textbook example: p = [0.01, 0.02, 0.03, 0.04, 0.5], q=0.05.
    Sorted ranks 1..5, thresholds = rank/5 * 0.05 = [0.01, 0.02, 0.03, 0.04, 0.05].
    p_(k) <= threshold_k for k=1..4 (0.01<=0.01, 0.02<=0.02, 0.03<=0.03,
    0.04<=0.04), but p_(5)=0.5 > 0.05. Largest satisfying k is 4 -> reject
    the 4 smallest p-values."""
    p_values = np.array([0.01, 0.02, 0.03, 0.04, 0.5])
    reject = benjamini_hochberg(p_values, fdr_q=0.05)
    assert reject.tolist() == [True, True, True, True, False]


def test_bh_no_rejections_when_all_pvalues_large():
    p_values = np.array([0.5, 0.6, 0.7, 0.8])
    reject = benjamini_hochberg(p_values, fdr_q=0.05)
    assert not reject.any()


def test_bh_all_rejections_when_all_pvalues_tiny():
    p_values = np.array([1e-6, 1e-7, 1e-8])
    reject = benjamini_hochberg(p_values, fdr_q=0.05)
    assert reject.all()


def test_bh_empty_input():
    assert benjamini_hochberg(np.array([])).tolist() == []


def test_bh_preserves_original_order():
    """Rejection flags must align with the original (unsorted) input order,
    not the internally-sorted order."""
    p_values = np.array([0.5, 0.001, 0.9, 0.002])
    reject = benjamini_hochberg(p_values, fdr_q=0.10)
    assert reject[1]  # 0.001, smallest
    assert reject[3]  # 0.002, second smallest
    assert not reject[0]
    assert not reject[2]
