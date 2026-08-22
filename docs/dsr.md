# Deflated Sharpe Ratio: derivation and assumptions

Implemented in `signal_noise.statistics.dsr`, following Bailey & Lopez de
Prado (2012, 2014). Cited, not reinvented -- this document records the
derivation as implemented and the assumptions baked into the code, not a
novel statistical contribution.

## Step 1: Probabilistic Sharpe Ratio (PSR)

Given an observed (estimated) Sharpe ratio `SR_hat` over `n` observations,
with sample skewness `gamma_3` and *raw* kurtosis `gamma_4` (normal = 3),
the PSR against a benchmark `SR*` is:

```
PSR(SR*) = Phi( (SR_hat - SR*) * sqrt(n - 1) / sqrt(1 - gamma_3*SR_hat + (gamma_4-1)/4 * SR_hat^2) )
```

where `Phi` is the standard normal CDF. When returns are normal
(`gamma_3=0, gamma_4=3`), the denominator collapses to 1 and this is
exactly a standard Sharpe-ratio z-test.

**Assumption:** returns are i.i.d. within the sample (no serial
correlation adjustment is applied here -- see `docs/limitations.md` for
this and other simplifications once written).

## Step 2: Expected maximum Sharpe ratio under N trials

Under the null hypothesis that all `N` independently-tested candidate
Sharpe ratios have zero true skill, extreme value theory gives the
expected maximum observed Sharpe ratio as:

```
E[max SR] = sqrt(V[SR]) * ( (1-e) * Z^-1(1 - 1/N) + e * Z^-1(1 - 1/(N*exp(1))) )
```

where `e` is the Euler-Mascheroni constant (~0.5772), `Z^-1` is the
standard normal inverse CDF (quantile function), and `V[SR]` is the
variance of Sharpe-ratio estimates across the N trials.

**Assumption:** `N` trials are independent. In practice, systematically
generated candidates (Phase 5) are often correlated (shared underlying
features, overlapping windows) -- this formula, taken at face value,
*understates* the true multiple-testing penalty when trials are
correlated. `V[SR]` should be estimated from the actual dispersion of
Sharpe ratios observed across the registered candidates, not assumed.

**Edge case:** with `N=1` there is no selection effect at all, so
`E[max SR] = 0` by definition -- the formula's own limit as `N -> 1` is
degenerate (`1 - 1/N -> 0`, whose inverse-CDF diverges), so this is
special-cased explicitly rather than silently producing a nonsensical
number.

## Step 3: Deflated Sharpe Ratio

```
DSR = PSR( E[max SR] )
```

i.e. the observed Sharpe ratio's PSR, evaluated against the expected
maximum Sharpe ratio one would get from N candidates with zero true
skill. A candidate only "survives" DSR if its observed performance
exceeds what pure multiple-testing luck already predicts.

## Reference-case testing

`tests/statistics/test_dsr.py` cross-checks every intermediate quantity
against `scipy.stats.norm`'s CDF/PPF directly (used here only as the
standard-normal primitive, never as a substitute for the DSR/PSR formula
itself), plus hand-computable special cases:

- `PSR(SR*=0, SR_hat=0)` must equal exactly 0.5 for normal returns (a
  z-score of 0 by construction).
- `E[max SR]` at `N=1` must be exactly 0.
- DSR must be strictly decreasing in `N` for fixed `SR_hat` and
  `sharpe_variance` (more trials -> a harder bar to clear).
