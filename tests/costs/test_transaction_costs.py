import pytest

from signal_noise.costs.transaction_costs import (
    net_return_pct,
    round_trip_cost_bps,
    spread_cost_bps,
)


def test_spread_cost_bps_hand_computed():
    # price=100, spread=0.02 -> half-spread=0.01 -> 0.01/100 * 10000 = 1.0 bps
    assert spread_cost_bps(price=100.0, spread=0.02) == pytest.approx(1.0)


def test_spread_cost_bps_rejects_negative_spread():
    with pytest.raises(ValueError):
        spread_cost_bps(price=100.0, spread=-0.01)


def test_spread_cost_bps_rejects_nonpositive_price():
    with pytest.raises(ValueError):
        spread_cost_bps(price=0.0, spread=0.01)


def test_round_trip_cost_hand_computed():
    # entry: price=100, spread=0.02 -> half-spread cost = 1.0 bps
    # exit:  price=101, spread=0.02 -> half-spread cost = (0.01/101)*10000 ~= 0.9901 bps
    # fee=10bps, slippage=1bps each side
    cost = round_trip_cost_bps(
        entry_price=100.0,
        exit_price=101.0,
        entry_spread=0.02,
        exit_spread=0.02,
        fee_bps=10.0,
        slippage_bps=1.0,
    )
    expected_entry = 10.0 + 1.0 + 1.0
    expected_exit = 10.0 + 1.0 + (0.01 / 101.0) * 10_000
    assert cost == pytest.approx(expected_entry + expected_exit)


def test_round_trip_cost_scales_with_fee():
    low_fee = round_trip_cost_bps(100.0, 100.0, 0.0, 0.0, fee_bps=1.0)
    high_fee = round_trip_cost_bps(100.0, 100.0, 0.0, 0.0, fee_bps=10.0)
    assert high_fee > low_fee


def test_net_return_pct_subtracts_costs():
    net = net_return_pct(gross_return_pct=0.001, round_trip_cost_bps_value=5.0)
    assert net == pytest.approx(0.001 - 0.0005)


def test_net_return_can_flip_sign_of_marginal_trade():
    """A small positive gross return can become negative once realistic
    costs are applied -- exactly the phenomenon this project exists to
    surface (a signal that looks real but isn't tradeable)."""
    net = net_return_pct(gross_return_pct=0.0003, round_trip_cost_bps_value=10.0)
    assert net < 0
