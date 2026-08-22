"""The survivor/failure funnel: the actual research centerpiece. Takes one
CandidateResult per registered signal (already backtested and audited
elsewhere -- this module does no computation of its own, only aggregation
and reporting) and produces funnel counts plus a characterization of what
distinguishes survivors from failures.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateResult:
    """One candidate's full audit trail, gate by gate. Each `survives_*`
    field is None if that gate was never reached (e.g. a candidate with
    zero trades never gets a DSR)."""

    signal_id: str
    family: str
    n_trades: int
    gross_sharpe: float | None
    dsr: float | None
    survives_dsr: bool | None
    net_sharpe_after_costs: float | None
    survives_costs: bool | None
    survives_regime_stability: bool | None


@dataclass(frozen=True)
class FunnelCounts:
    n_total: int
    n_backtested: int  # produced at least one trade
    n_survives_dsr: int
    n_survives_costs: int  # AND survives_dsr
    n_survives_regime_stability: int  # AND survives_dsr AND survives_costs


def build_survivor_funnel(results: list[CandidateResult]) -> FunnelCounts:
    """Each gate is cumulative: a candidate only counts toward a later gate
    if it also passed every earlier one, matching the architecture's
    sequential funnel (N tested -> so many looked promising -> ...)."""
    n_total = len(results)
    n_backtested = sum(1 for r in results if r.n_trades > 0)
    n_survives_dsr = sum(1 for r in results if r.survives_dsr)
    n_survives_costs = sum(1 for r in results if r.survives_dsr and r.survives_costs)
    n_survives_regime = sum(
        1
        for r in results
        if r.survives_dsr and r.survives_costs and r.survives_regime_stability
    )
    return FunnelCounts(
        n_total=n_total,
        n_backtested=n_backtested,
        n_survives_dsr=n_survives_dsr,
        n_survives_costs=n_survives_costs,
        n_survives_regime_stability=n_survives_regime,
    )


def final_survivors(results: list[CandidateResult]) -> list[CandidateResult]:
    """Candidates that cleared every gate currently available. This is NOT
    the same as "proven profitable live" -- it is only "not yet rejected by
    any implemented gate" (frozen final-OOS evaluation, per
    docs/experiment_protocol.md, is a separate, later gate)."""
    return [
        r
        for r in results
        if r.survives_dsr and r.survives_costs and r.survives_regime_stability
    ]


def characterize_survivors_vs_failures(results: list[CandidateResult]) -> dict:
    """A first-pass characterization of what distinguishes survivors from
    failures: family distribution and average trade count in each group.
    Only candidates that were actually backtested (n_trades > 0) are
    included -- candidates that never traded have nothing to characterize."""
    backtested = [r for r in results if r.n_trades > 0]
    survivors = final_survivors(backtested)
    failures = [r for r in backtested if r not in survivors]

    def family_counts(group: list[CandidateResult]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for r in group:
            counts[r.family] = counts.get(r.family, 0) + 1
        return counts

    def avg_trades(group: list[CandidateResult]) -> float | None:
        if not group:
            return None
        return sum(r.n_trades for r in group) / len(group)

    return {
        "n_survivors": len(survivors),
        "n_failures": len(failures),
        "survivor_family_counts": family_counts(survivors),
        "failure_family_counts": family_counts(failures),
        "survivor_avg_trades": avg_trades(survivors),
        "failure_avg_trades": avg_trades(failures),
    }
