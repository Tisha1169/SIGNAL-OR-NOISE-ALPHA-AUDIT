import pytest

from signal_noise.costs.market_impact import sensitivity_sweep, square_root_impact


def test_square_root_impact_hand_computed():
    # coefficient=2, sigma=0.1, participation_rate=0.25 -> sqrt(0.25)=0.5
    assert square_root_impact(sigma=0.1, participation_rate=0.25, coefficient=2.0) == pytest.approx(
        2.0 * 0.1 * 0.5
    )


def test_impact_scales_sublinearly_with_participation_rate():
    """Doubling participation rate must NOT double impact (sqrt scaling)."""
    low = square_root_impact(sigma=0.1, participation_rate=0.1, coefficient=1.0)
    high = square_root_impact(sigma=0.1, participation_rate=0.2, coefficient=1.0)
    assert high < 2 * low
    assert high > low


def test_zero_participation_rate_gives_zero_impact():
    assert square_root_impact(sigma=0.1, participation_rate=0.0) == 0.0


def test_rejects_negative_inputs():
    with pytest.raises(ValueError):
        square_root_impact(sigma=-0.1, participation_rate=0.1)
    with pytest.raises(ValueError):
        square_root_impact(sigma=0.1, participation_rate=-0.1)
    with pytest.raises(ValueError):
        square_root_impact(sigma=0.1, participation_rate=0.1, coefficient=-1.0)


def test_sensitivity_sweep_produces_one_entry_per_multiplier():
    result = sensitivity_sweep(
        sigma=0.1, participation_rate=0.1, base_coefficient=1.0, multipliers=(1.0, 2.0, 3.0)
    )
    assert set(result.keys()) == {1.0, 2.0, 3.0}
    assert result[2.0] == pytest.approx(2 * result[1.0])
    assert result[3.0] == pytest.approx(3 * result[1.0])


def test_sensitivity_sweep_monotonically_increasing():
    result = sensitivity_sweep(sigma=0.1, participation_rate=0.1, base_coefficient=1.0)
    values = [result[m] for m in sorted(result)]
    assert values == sorted(values)
    assert values[0] < values[-1]
