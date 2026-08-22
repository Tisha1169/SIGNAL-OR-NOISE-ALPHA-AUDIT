import polars as pl
import pytest

from signal_noise.backtest.leakage_checks import (
    LeakageError,
    check_no_lookahead,
    is_leakage_free,
)


@pytest.fixture
def frame() -> pl.DataFrame:
    return pl.DataFrame({"price": [100.0, 101.0, 99.0, 102.0, 98.0, 103.0]})


def _safe_causal_signal(frame: pl.DataFrame) -> pl.Series:
    """Uses only the current and past rows: a rolling mean of the price."""
    return frame["price"].rolling_mean(window_size=2)


def _deliberately_leaky_signal(frame: pl.DataFrame) -> pl.Series:
    """Deliberately peeks at the NEXT row's price -- a textbook lookahead bug."""
    return frame["price"].shift(-1)


def test_safe_signal_passes(frame):
    check_no_lookahead(_safe_causal_signal, frame)  # should not raise
    assert is_leakage_free(_safe_causal_signal, frame)


def test_leaky_signal_is_caught(frame):
    with pytest.raises(LeakageError):
        check_no_lookahead(_deliberately_leaky_signal, frame)
    assert not is_leakage_free(_deliberately_leaky_signal, frame)


def test_mismatched_length_raises(frame):
    def bad_fn(f):
        return f["price"][:-1]  # returns fewer rows than input

    with pytest.raises(LeakageError):
        check_no_lookahead(bad_fn, frame)


def test_centered_rolling_window_is_caught_as_leaky(frame):
    """A centered rolling window is a common, subtler leakage bug: it uses
    one row *after* t to compute t's value."""

    def centered_signal(f: pl.DataFrame) -> pl.Series:
        return f["price"].rolling_mean(window_size=3, center=True)

    assert not is_leakage_free(centered_signal, frame)
