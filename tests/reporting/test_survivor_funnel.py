from signal_noise.reporting.survivor_funnel import (
    CandidateResult,
    build_survivor_funnel,
    characterize_survivors_vs_failures,
    final_survivors,
)


def _result(**overrides) -> CandidateResult:
    defaults = dict(
        signal_id="x",
        family="orderbook",
        n_trades=100,
        gross_sharpe=0.5,
        dsr=0.8,
        survives_dsr=True,
        net_sharpe_after_costs=0.3,
        survives_costs=True,
        survives_regime_stability=True,
    )
    defaults.update(overrides)
    return CandidateResult(**defaults)


def test_funnel_counts_are_cumulative():
    results = [
        _result(signal_id="a"),  # survives everything
        _result(signal_id="b", survives_costs=False),  # dies at costs
        _result(signal_id="c", survives_dsr=False, survives_costs=True),  # dies at DSR
        _result(signal_id="d", n_trades=0, survives_dsr=None, survives_costs=None,
                 survives_regime_stability=None),  # never backtested
    ]
    funnel = build_survivor_funnel(results)
    assert funnel.n_total == 4
    assert funnel.n_backtested == 3
    assert funnel.n_survives_dsr == 2  # a and b have survives_dsr=True; c is False


def test_funnel_dsr_survivor_count_is_correct():
    results = [
        _result(signal_id="a", survives_dsr=True),
        _result(signal_id="b", survives_dsr=True),
        _result(signal_id="c", survives_dsr=False),
    ]
    funnel = build_survivor_funnel(results)
    assert funnel.n_survives_dsr == 2


def test_funnel_costs_gate_requires_dsr_survival_too():
    """A candidate that survives costs but NOT DSR must not count toward
    the costs-survivor gate -- gates are cumulative, not independent."""
    results = [
        _result(signal_id="a", survives_dsr=False, survives_costs=True),
    ]
    funnel = build_survivor_funnel(results)
    assert funnel.n_survives_dsr == 0
    assert funnel.n_survives_costs == 0


def test_funnel_regime_gate_requires_all_earlier_gates():
    results = [
        _result(
            signal_id="a", survives_dsr=True, survives_costs=False, survives_regime_stability=True
        ),
    ]
    funnel = build_survivor_funnel(results)
    assert funnel.n_survives_regime_stability == 0


def test_empty_results_gives_zero_funnel():
    funnel = build_survivor_funnel([])
    assert funnel.n_total == 0
    assert funnel.n_backtested == 0
    assert funnel.n_survives_dsr == 0


def test_final_survivors_returns_only_full_clears():
    results = [
        _result(signal_id="a"),  # survives all
        _result(signal_id="b", survives_costs=False),
    ]
    survivors = final_survivors(results)
    assert len(survivors) == 1
    assert survivors[0].signal_id == "a"


def test_characterize_survivors_vs_failures_family_counts():
    results = [
        _result(signal_id="a", family="orderbook"),  # survivor
        _result(signal_id="b", family="orderflow", survives_costs=False),  # failure
        _result(signal_id="c", family="orderflow", survives_costs=False),  # failure
        _result(signal_id="d", n_trades=0, dsr=None, survives_dsr=None,
                 survives_costs=None, survives_regime_stability=None),  # excluded (never traded)
    ]
    summary = characterize_survivors_vs_failures(results)
    assert summary["n_survivors"] == 1
    assert summary["n_failures"] == 2
    assert summary["survivor_family_counts"] == {"orderbook": 1}
    assert summary["failure_family_counts"] == {"orderflow": 2}


def test_characterize_handles_no_survivors():
    results = [_result(signal_id="a", survives_costs=False)]
    summary = characterize_survivors_vs_failures(results)
    assert summary["n_survivors"] == 0
    assert summary["survivor_avg_trades"] is None
