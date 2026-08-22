# Market impact model

Implemented in `signal_noise.costs.market_impact`.

## Model

```
impact = coefficient * sigma * sqrt(participation_rate)
```

- `sigma`: realized volatility over the relevant horizon, in the same
  units as the desired return output (a fraction, not bps).
- `participation_rate`: the trade's size as a fraction of available
  liquidity/volume over that horizon.
- `coefficient`: a calibration constant.

This is the standard practitioner square-root law: impact grows with the
square root of participation rate, not linearly -- doubling order size
does not double impact. It is a widely-used approximation, not a novel
contribution of this project.

## Calibration status

`configs/costs.yaml`'s default `coefficient: 1.0` is a **deliberately
uncalibrated placeholder**, not a value fit to this project's captured
data. Calibrating it properly would require enough captured trade/depth
data to estimate a real relationship between participation rate and
realized price impact -- out of reach with the short verification
captures used so far (see `docs/data.md`).

Because the coefficient is uncertain, `signal_noise.costs.market_impact.sensitivity_sweep`
reports impact under multiple coefficient multipliers (1x/2x/3x by
default, per `configs/costs.yaml`'s `market_impact.sensitivity_multipliers`)
rather than a single point estimate. Any survivor-funnel result that
depends on the market impact model should be read alongside this
sensitivity range, not the 1x number alone.

## What would change this

Once the multi-day capture (tracked in `docs/data.md`) exists, the
coefficient should be estimated from the actual relationship between
trade size (as a fraction of realized volume in the following N seconds)
and the realized price move that followed, and this document updated with
the fitted value, its confidence interval, and the data window it was
fit on.
