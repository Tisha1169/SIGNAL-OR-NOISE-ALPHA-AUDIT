import pytest

from signal_noise.backtest.cv import purged_embargoed_walk_forward_splits


def test_splits_are_chronologically_ordered():
    splits = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=0, embargo=0)
    assert len(splits) == 4
    for split in splits:
        assert max(split.train_idx) < min(split.test_idx)


def test_test_folds_are_contiguous_and_cover_remaining_range():
    splits = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=0, embargo=0)
    all_test_idx = sorted(idx for split in splits for idx in split.test_idx)
    # test folds should be contiguous, non-overlapping, and increasing
    assert all_test_idx == list(range(all_test_idx[0], all_test_idx[0] + len(all_test_idx)))
    for a, b in zip(splits, splits[1:], strict=False):
        assert max(a.test_idx) < min(b.test_idx)


def test_purge_removes_training_samples_near_test_boundary():
    no_purge = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=0, embargo=0)
    with_purge = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=5, embargo=0)
    for a, b in zip(no_purge, with_purge, strict=False):
        assert len(b.train_idx) <= len(a.train_idx) - 5 + 1
        # the last `purge` indices right before the test fold must be absent
        test_start = min(b.test_idx)
        assert all(idx < test_start - 5 for idx in b.train_idx[-1:] or [test_start - 6])


def test_embargo_excludes_indices_from_later_train_sets():
    splits = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=0, embargo=5)
    for earlier, later in zip(splits, splits[1:], strict=False):
        embargoed_zone = range(max(earlier.test_idx) + 1, max(earlier.test_idx) + 1 + 5)
        assert not any(idx in later.train_idx for idx in embargoed_zone)


def test_no_split_has_empty_train_or_test():
    splits = purged_embargoed_walk_forward_splits(100, n_splits=4, purge=2, embargo=2)
    for split in splits:
        assert len(split.train_idx) > 0
        assert len(split.test_idx) > 0


def test_train_never_overlaps_test_across_all_folds():
    splits = purged_embargoed_walk_forward_splits(200, n_splits=6, purge=3, embargo=3)
    for split in splits:
        assert set(split.train_idx).isdisjoint(set(split.test_idx))


def test_purge_too_large_raises():
    with pytest.raises(ValueError):
        purged_embargoed_walk_forward_splits(20, n_splits=4, purge=100, embargo=0)


def test_too_few_samples_for_splits_raises():
    with pytest.raises(ValueError):
        purged_embargoed_walk_forward_splits(3, n_splits=4)


def test_invalid_n_splits_raises():
    with pytest.raises(ValueError):
        purged_embargoed_walk_forward_splits(100, n_splits=0)


def test_negative_purge_or_embargo_raises():
    with pytest.raises(ValueError):
        purged_embargoed_walk_forward_splits(100, n_splits=2, purge=-1)
    with pytest.raises(ValueError):
        purged_embargoed_walk_forward_splits(100, n_splits=2, embargo=-1)
