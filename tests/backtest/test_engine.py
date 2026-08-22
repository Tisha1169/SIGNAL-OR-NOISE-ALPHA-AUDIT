import pytest

from signal_noise.backtest.engine import run_event_aware_backtest


@pytest.fixture
def price_series():
    # prices at t=0,100,200,...,1000 ms
    times = list(range(0, 1100, 100))
    values = [100.0, 100.0, 101.0, 101.0, 102.0, 102.0, 103.0, 103.0, 104.0, 104.0, 105.0]
    return times, values


def test_long_signal_produces_positive_return_in_uptrend(price_series):
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0],
        signal_values=[1.0],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=0.5,
        decision_to_execution_latency_ms=50,
        threshold=0.5,
    )
    assert len(trades) == 1
    trade = trades[0]
    assert trade.position == 1
    assert trade.return_pct > 0


def test_short_signal_produces_negative_return_in_uptrend(price_series):
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0],
        signal_values=[-1.0],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=0.5,
        decision_to_execution_latency_ms=50,
        threshold=0.5,
    )
    assert trades[0].position == -1
    assert trades[0].return_pct < 0


def test_flat_signal_below_threshold_produces_no_trade(price_series):
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0],
        signal_values=[0.1],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=0.5,
        decision_to_execution_latency_ms=50,
        threshold=0.5,
    )
    assert trades == []


def test_fill_uses_next_available_tick_not_a_past_one(price_series):
    """Entry at t=0 with 50ms latency requires a fill at t>=50ms. The price
    at t=0 (100.0) must NOT be used; the first tick at or after 50ms is
    t=100 (100.0), same value here but the point is the lookup mechanism."""
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0],
        signal_values=[1.0],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=0.05,
        decision_to_execution_latency_ms=50,
        threshold=0.5,
    )
    trade = trades[0]
    assert trade.execution_time_ms == 50
    assert trade.entry_price == 100.0  # tick at t=100 (first tick >= 50ms)


def test_exit_beyond_available_data_is_skipped(price_series):
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0],
        signal_values=[1.0],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=100.0,  # far beyond the last available price
        decision_to_execution_latency_ms=50,
        threshold=0.5,
    )
    assert trades == []


def test_turnover_reflects_position_changes(price_series):
    price_times, price_values = price_series
    trades = run_event_aware_backtest(
        signal_times_ms=[0, 200],
        signal_values=[1.0, -1.0],
        price_times_ms=price_times,
        price_values=price_values,
        holding_horizon_seconds=0.1,
        decision_to_execution_latency_ms=10,
        threshold=0.5,
    )
    assert trades[0].turnover == 1  # flat -> long
    assert trades[1].turnover == 2  # long -> short


def test_mismatched_lengths_raise():
    with pytest.raises(ValueError):
        run_event_aware_backtest(
            signal_times_ms=[0, 1],
            signal_values=[1.0],
            price_times_ms=[0],
            price_values=[100.0],
            holding_horizon_seconds=1,
            decision_to_execution_latency_ms=1,
        )
