# Probability of Backtest Overfitting (PBO): derivation and assumptions

Implemented in `signal_noise.statistics.cscv_pbo`, following Bailey,
Borwein, Lopez de Prado & Zhu, "The Probability of Backtest Overfitting"
(2014). Cited, not reinvented.

## Combinatorially Symmetric Cross-Validation (CSCV)

Given a (T periods x N strategies) matrix of returns:

1. Split the T periods into `n_blocks` equal, contiguous blocks.
2. Enumerate every way of choosing exactly half the blocks as the
   in-sample (IS) set; the complementary half is out-of-sample (OOS).
   There are `C(n_blocks, n_blocks/2)` such splits.
3. For each split: find the strategy with the best IS performance, then
   find that same strategy's *rank* (not raw performance) among all N
   strategies' OOS performances.
4. Convert the rank `r` (1..N) to a relative rank `omega = r / (N+1)` and
   a logit `lambda = ln(omega / (1 - omega))`.

`lambda > 0` means the IS-best strategy also performed above the OOS
median (rank held up out of sample); `lambda <= 0` means it performed at
or below the OOS median (the IS-best status was a fluke -- exactly what
overfitting looks like).

## PBO

```
PBO = fraction of CSCV splits where lambda <= 0
```

The intuitive reading: PBO is the probability that picking "whichever
strategy looked best in-sample" would have handed you a below-median
strategy out-of-sample. For a set of candidates with no genuine
differentiating skill, this should sit near 0.5 (by symmetry -- IS
performance carries no OOS-predictive information). For a set where one
strategy has real, persistent skill, PBO should be low (that strategy
tends to win both IS and OOS).

## Assumptions

- Blocks are treated as approximately exchangeable within each half; this
  is the same i.i.d.-within-sample assumption noted in `docs/dsr.md`.
- `n_blocks` must evenly divide the period count and must be even. Larger
  `n_blocks` gives more IS/OOS combinations (finer resolution) at the cost
  of shorter individual blocks (noisier per-block performance estimates);
  16 is the value used in the original paper's examples and is the
  library default here, but the caller can override it.
- Ties in OOS performance are broken by average rank (`scipy.stats.rankdata`
  default), a standard convention that keeps `omega` strictly in (0, 1)
  and avoids a divide-by-zero in the logit.

## Reference-case testing

`tests/statistics/test_cscv_pbo.py` verifies PBO's defining property on
two synthetic strategy sets, not real market data (constructing labeled
ground truth from real data isn't possible -- true skill isn't known):

- **Pure noise**: N strategies, all i.i.d. zero-mean noise with no true
  skill differences. PBO should sit near 0.5 -- being the IS winner
  should carry no OOS-predictive power.
- **One genuinely skillful strategy**: one strategy has a real, large,
  consistent positive mean return baked into every block; the rest are
  noise. PBO should be low -- the skillful strategy should dominate both
  IS and OOS almost every time.
