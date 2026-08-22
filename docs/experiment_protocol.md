# Experiment protocol: explore -> freeze -> audit -> final OOS

Implemented mechanically in `signal_noise.experiments.protocol.ExperimentProtocol`
so the discipline below is enforced by the code, not just documentation
someone has to remember to follow.

## Phases

1. **explore** -- unrestricted iteration on the explore split (per
   `configs/backtest.yaml`'s `phase_split.explore` fraction of the
   captured dataset, in time order). No access to the audit or final OOS
   splits. This is where feature/signal/threshold choices get made.

2. **freeze** -- once methodology (features, the signal registry,
   backtest configuration, statistical gates) is settled, `freeze(git_commit)`
   is called with the git commit hash of the frozen state. This should
   correspond to an actual git tag in the repository (e.g. `git tag
   freeze-v1 <commit>`) so the frozen methodology is independently
   verifiable later. After this call, `ExperimentProtocol` refuses a
   second `freeze()` call -- methodology cannot be re-frozen mid-protocol.

3. **audit** -- the frozen methodology is run exactly once on the audit
   split (`phase_split.freeze_audit`). `run_audit()` raises
   `ProtocolViolation` if called before `freeze()`, or a second time.

4. **final_oos** -- the frozen methodology is run exactly once on the
   final holdout split (`phase_split.final_oos`), which up to this point
   has never been touched by any code path. `run_final_oos()` raises
   `ProtocolViolation` if called before `run_audit()`, or a second time.

## Why this matters

The entire point of a frozen final holdout is that no result computed on
it can have influenced any decision (which features to keep, which
threshold to use, which signals to drop) that shaped the methodology
being tested. A protocol that *could* be run against the holdout multiple
times, or before methodology is actually frozen, would silently
reintroduce exactly the kind of look-ahead/selection bias the rest of
this project's statistical machinery (DSR, PBO, Bonferroni/BH-FDR) is
built to detect in signals -- except this time in the *methodology*
itself, which none of those tools would catch.

## Relationship to signal_noise.experiments.tracker

`ExperimentProtocol` enforces *when* work is allowed to happen;
`ExperimentTracker` records *what* happened (params, results, git commit)
at each phase, independent of whether the protocol's gating was used.
Every logged experiment should carry the git commit and phase it ran
under, so the eventual survivor-funnel report (Phase 12) can trace every
number back to a specific, reproducible run.
