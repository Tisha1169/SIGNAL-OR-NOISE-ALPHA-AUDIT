"""Square-root market impact model: the standard practitioner
approximation that price impact scales with the square root of the
participation rate (order size / available volume), not linearly --
doubling your participation rate does not double your impact.

    impact = coefficient * sigma * sqrt(participation_rate)

`sigma` is the asset's realized volatility over the relevant horizon (same
units as the desired return -- e.g. a fraction, not bps) and
`participation_rate` is the trade's size as a fraction of available
liquidity/volume over that horizon. `coefficient` is calibrated from data
where possible; where it isn't, configs/costs.yaml's default of 1.0 is a
deliberately conservative placeholder, swept via the sensitivity
multipliers below rather than trusted at face value.
"""

from __future__ import annotations


def square_root_impact(sigma: float, participation_rate: float, coefficient: float = 1.0) -> float:
    if sigma < 0:
        raise ValueError(f"sigma must be >= 0, got {sigma}")
    if participation_rate < 0:
        raise ValueError(f"participation_rate must be >= 0, got {participation_rate}")
    if coefficient < 0:
        raise ValueError(f"coefficient must be >= 0, got {coefficient}")
    return coefficient * sigma * participation_rate**0.5


def sensitivity_sweep(
    sigma: float,
    participation_rate: float,
    base_coefficient: float,
    multipliers: tuple[float, ...] = (1.0, 2.0, 3.0),
) -> dict[float, float]:
    """Impact estimates under each coefficient multiplier in `multipliers`,
    keyed by the multiplier itself. Used because the impact coefficient is
    inherently uncertain -- reporting a single point estimate would
    overstate confidence in exactly the number the research question is
    designed to interrogate."""
    return {
        m: square_root_impact(sigma, participation_rate, base_coefficient * m)
        for m in multipliers
    }
