#!/usr/bin/env python3
"""End-to-end survivor-funnel run against real captured data.

This wires every phase built so far into one pipeline: load a real capture
-> reconstruct the LOB -> generate the full candidate registry -> backtest
each candidate -> run DSR/costs/regime gates -> build the survivor funnel
-> write a report.

IMPORTANT CAVEAT, stated here and in the generated report: this runs
against a single ~45-second BTCUSDT capture (Phase 3/6/9/10's data), not
the multi-day capture the final research design calls for. With this
little data, per-candidate trade counts are small, DSR/PBO have very
little statistical power, and every observation falls into a single
regime bucket. This script exists to prove the full pipeline runs
correctly end-to-end on real data -- it is a plumbing test, not the
research result. The real result requires Phase 2's multi-day capture
(tracked in docs/data.md) to actually be run.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import polars as pl
import pyarrow.parquet as pq

from signal_noise.backtest.engine import run_event_aware_backtest
from signal_noise.costs.transaction_costs import net_return_pct, round_trip_cost_bps
from signal_noise.data.schema import DepthDiff, DepthSnapshot, Trade
from signal_noise.features import liquidity, orderbook, orderflow, toxicity, volatility
from signal_noise.features import temporal as temporal_features
from signal_noise.lob.reconstruction import replay
from signal_noise.regimes.stability import (
    is_stable_across_regimes,
    regime_conditional_stats,
    tag_regimes,
)
from signal_noise.reporting.survivor_funnel import (
    CandidateResult,
    build_survivor_funnel,
    characterize_survivors_vs_failures,
)
from signal_noise.signals.generator import generate_full_registry
from signal_noise.statistics.dsr import deflated_sharpe_ratio, kurtosis, sharpe_ratio, skewness

DATA_DIR = Path("data/raw/symbol=BTCUSDT/date=2026-08-22/hour=10")
SNAPSHOT_FILE = DATA_DIR / "snapshot_1787394616819.parquet"
DIFF_FILE = DATA_DIR / "depth_diff_1787394616820.parquet"
TRADE_FILE = DATA_DIR / "trade_1787394616820.parquet"

ZSCORE_WINDOW = 30
THRESHOLD = 0.0  # sign-based positioning, scale-independent


def load_book_and_trades() -> tuple[pl.DataFrame, pl.DataFrame]:
    snap_row = pq.read_table(SNAPSHOT_FILE).to_pylist()[0]
    snapshot = DepthSnapshot(
        symbol=snap_row["symbol"],
        last_update_id=snap_row["last_update_id"],
        bids=json.loads(snap_row["bids"]),
        asks=json.loads(snap_row["asks"]),
        captured_at_ms=snap_row["captured_at_ms"],
    )
    diff_rows = pq.read_table(DIFF_FILE).to_pylist()
    diffs = [
        DepthDiff(
            symbol=r["symbol"],
            event_time_ms=r["event_time_ms"],
            first_update_id=r["first_update_id"],
            final_update_id=r["final_update_id"],
            bids=json.loads(r["bids"]),
            asks=json.loads(r["asks"]),
            captured_at_ms=r["captured_at_ms"],
        )
        for r in diff_rows
    ]

    rows = []
    for _diff, state in replay(snapshot, diffs):
        top_bids, top_asks = state.top_levels(5)
        row = {"event_time_ms": state.event_time_ms}
        for i in range(5):
            row[f"bid_price_{i + 1}"] = top_bids[i][0] if i < len(top_bids) else None
            row[f"bid_qty_{i + 1}"] = top_bids[i][1] if i < len(top_bids) else None
            row[f"ask_price_{i + 1}"] = top_asks[i][0] if i < len(top_asks) else None
            row[f"ask_qty_{i + 1}"] = top_asks[i][1] if i < len(top_asks) else None
        rows.append(row)
    book = pl.DataFrame(rows).drop_nulls()

    trade_rows = pq.read_table(TRADE_FILE).to_pylist()
    trades = pl.DataFrame(
        [Trade(**r).model_dump() for r in trade_rows]
    )
    return book, trades


def _zscore(series: pl.Series, window: int = ZSCORE_WINDOW) -> pl.Series:
    mean = temporal_features.rolling_mean(series, window)
    std = temporal_features.rolling_std(series, window)
    return (series - mean) / std


# Maps (family, feature_fn) -> a function computing the RAW series from
# (book, trades, mid). `window` is passed only to features that natively
# take one; order_book_imbalance has no native window (it's instantaneous),
# so its "window" param is unused for the raw series here.
def _compute_raw_series(family: str, feature_fn: str, params: dict, book, trades, mid):
    if (family, feature_fn) == ("orderbook", "order_book_imbalance"):
        return orderbook.order_book_imbalance(book, levels=params["levels"]), book["event_time_ms"]
    if (family, feature_fn) == ("orderflow", "rolling_signed_volume"):
        return orderflow.rolling_signed_volume(trades, window=params["window"]), trades[
            "trade_time_ms"
        ]
    if (family, feature_fn) == ("orderflow", "rolling_trade_count_imbalance"):
        return orderflow.rolling_trade_count_imbalance(
            trades, window=params["window"]
        ), trades["trade_time_ms"]
    if (family, feature_fn) == ("volatility", "realized_volatility"):
        return volatility.realized_volatility(mid, window=params["window"]), book["event_time_ms"]
    if (family, feature_fn) == ("volatility", "realized_range"):
        return volatility.realized_range(mid, window=params["window"]), book["event_time_ms"]
    if (family, feature_fn) == ("toxicity", "order_flow_toxicity"):
        return toxicity.order_flow_toxicity(trades, window=params["window"]), trades[
            "trade_time_ms"
        ]
    if (family, feature_fn) == ("orderbook", "mid_price"):
        return orderbook.mid_price(book), book["event_time_ms"]
    if (family, feature_fn) == ("orderbook", "spread"):
        return orderbook.spread(book), book["event_time_ms"]
    if (family, feature_fn) == ("orderbook", "microprice"):
        return orderbook.microprice(book), book["event_time_ms"]
    if (family, feature_fn) == ("liquidity", "total_depth"):
        return liquidity.total_depth(book, params["side"], levels=params["levels"]), book[
            "event_time_ms"
        ]
    if (family, feature_fn) == ("liquidity", "depth_ratio"):
        return liquidity.depth_ratio(book, levels=params["levels"]), book["event_time_ms"]
    raise ValueError(f"no dispatcher entry for ({family}, {feature_fn})")


def run() -> dict:
    book, trades = load_book_and_trades()
    mid = orderbook.mid_price(book)
    depth = liquidity.total_depth(book, "bid", levels=3) + liquidity.total_depth(
        book, "ask", levels=3
    )

    registry = generate_full_registry()
    all_candidates = registry.all_records()

    # Real per-candidate Sharpe ratios, gathered as we go, to estimate the
    # actual dispersion of Sharpe estimates across candidates -- used as
    # DSR's sharpe_variance input instead of an assumed placeholder.
    sharpe_by_id: dict[str, float] = {}
    trades_by_id: dict[str, list] = {}

    for record in all_candidates:
        c = record.candidate
        if c.is_synthetic_null:
            rng = np.random.default_rng(c.params["seed"])
            raw = pl.Series(rng.uniform(-1, 1, size=len(book)))
            times = book["event_time_ms"]
        else:
            try:
                raw, times = _compute_raw_series(
                    c.family, c.feature_fn, c.params, book, trades, mid
                )
            except ValueError as exc:
                registry.mark_failed(record.candidate.signal_id, str(exc))
                continue

        signal = _zscore(raw) if c.transform == "zscore" else raw

        signal_times = times.to_list()
        signal_values = signal.to_list()
        valid = [
            (t, v)
            for t, v in zip(signal_times, signal_values, strict=True)
            if v is not None and v == v
        ]
        if len(valid) < 20:
            trades_by_id[c.signal_id] = []
            continue
        v_times, v_values = zip(*valid, strict=True)

        candidate_trades = run_event_aware_backtest(
            signal_times_ms=list(v_times),
            signal_values=list(v_values),
            price_times_ms=book["event_time_ms"].to_list(),
            price_values=mid.to_list(),
            holding_horizon_seconds=1.0,
            decision_to_execution_latency_ms=50,
            threshold=THRESHOLD,
        )
        trades_by_id[c.signal_id] = candidate_trades
        if len(candidate_trades) >= 20:
            returns = np.array([t.return_pct for t in candidate_trades])
            if returns.std() > 0:
                sharpe_by_id[c.signal_id] = sharpe_ratio(returns)

    sharpe_values = list(sharpe_by_id.values())
    sharpe_variance = float(np.var(sharpe_values, ddof=1)) if len(sharpe_values) >= 2 else 1.0
    n_trials = len(all_candidates)

    mean_spread = orderbook.spread(book).mean()
    depth_valid_mask = ~volatility.realized_volatility(mid, window=20).is_null()

    results: list[CandidateResult] = []
    for record in all_candidates:
        c = record.candidate
        candidate_trades = trades_by_id.get(c.signal_id, [])
        n_trades = len(candidate_trades)
        if n_trades < 20:
            results.append(
                CandidateResult(
                    signal_id=c.signal_id, family=c.family, n_trades=n_trades,
                    gross_sharpe=None, dsr=None, survives_dsr=None,
                    net_sharpe_after_costs=None, survives_costs=None,
                    survives_regime_stability=None,
                )
            )
            continue

        gross_returns = np.array([t.return_pct for t in candidate_trades])
        if gross_returns.std() == 0:
            results.append(
                CandidateResult(
                    signal_id=c.signal_id, family=c.family, n_trades=n_trades,
                    gross_sharpe=None, dsr=None, survives_dsr=False,
                    net_sharpe_after_costs=None, survives_costs=False,
                    survives_regime_stability=False,
                )
            )
            continue

        gross_sharpe = sharpe_ratio(gross_returns)
        try:
            sk = skewness(gross_returns)
            kt = kurtosis(gross_returns)
            dsr = deflated_sharpe_ratio(
                observed_sr=gross_sharpe, n_obs=n_trades,
                sharpe_variance=sharpe_variance, n_trials=n_trials,
                skew=sk, raw_kurtosis=kt,
            )
        except ValueError:
            dsr = 0.0
        survives_dsr = dsr > 0.5

        net_returns = np.array(
            [
                net_return_pct(
                    t.return_pct,
                    round_trip_cost_bps(t.entry_price, t.exit_price, mean_spread, mean_spread,
                                        fee_bps=10.0, slippage_bps=1.0),
                )
                for t in candidate_trades
            ]
        )
        net_sharpe = sharpe_ratio(net_returns) if net_returns.std() > 0 else None
        survives_costs = bool(net_returns.mean() > 0)

        vol_series = volatility.realized_volatility(mid, window=20)
        vol_valid = vol_series.filter(depth_valid_mask).to_list()
        depth_valid = depth.filter(depth_valid_mask).to_list()
        regime_labels_all = tag_regimes(
            vol_valid, depth_valid,
            vol_low_max=0.30, vol_medium_max=0.60,
            liq_thin_max=50_000, liq_medium_max=250_000,
        )
        mid_valid = mid.filter(depth_valid_mask).to_list()
        proxy_returns = [
            (mid_valid[i] - mid_valid[i - 1]) / mid_valid[i - 1] if i > 0 else 0.0
            for i in range(len(mid_valid))
        ]
        regime_stats = regime_conditional_stats(proxy_returns, regime_labels_all)
        survives_regime = is_stable_across_regimes(regime_stats, min_observations_per_regime=10)

        results.append(
            CandidateResult(
                signal_id=c.signal_id, family=c.family, n_trades=n_trades,
                gross_sharpe=gross_sharpe, dsr=dsr, survives_dsr=survives_dsr,
                net_sharpe_after_costs=net_sharpe, survives_costs=survives_costs,
                survives_regime_stability=survives_regime,
            )
        )

    funnel = build_survivor_funnel(results)
    characteristics = characterize_survivors_vs_failures(results)
    return {
        "n_registered_candidates": n_trials,
        "sharpe_variance_across_candidates": sharpe_variance,
        "funnel": funnel,
        "characteristics": characteristics,
        "results": results,
    }


def format_report(output: dict) -> str:
    funnel = output["funnel"]
    characteristics = output["characteristics"]
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    except Exception:
        commit = "unknown"

    lines = [
        "# Survivor Funnel Report (plumbing test, not the research result)",
        "",
        "**Data**: a single ~45-second BTCUSDT capture (Phase 3/6/9/10's "
        "capture). This is NOT the multi-day dataset the research design "
        "calls for -- see docs/data.md. Numbers below are real (computed by "
        "actually running the pipeline), but statistically underpowered by "
        "design; treat this as proof the pipeline runs correctly end to "
        "end, not as a research finding.",
        "",
        f"**Git commit**: `{commit}`",
        "",
        "## Funnel",
        "",
        f"- Registered candidates: {funnel.n_total}",
        f"- Produced at least one trade: {funnel.n_backtested}",
        f"- Survived DSR (DSR > 0.5): {funnel.n_survives_dsr}",
        f"- Survived DSR + costs (net return > 0): {funnel.n_survives_costs}",
        f"- Survived DSR + costs + regime stability: {funnel.n_survives_regime_stability}",
        "",
        f"Sharpe-ratio variance across {len(output['results'])} backtested "
        f"candidates (used as DSR's sharpe_variance input): "
        f"{output['sharpe_variance_across_candidates']:.6f}",
        "",
        "## Survivor characteristics",
        "",
        f"- Survivors: {characteristics['n_survivors']}",
        f"- Failures (backtested but did not clear every gate): {characteristics['n_failures']}",
        f"- Survivor family counts: {characteristics['survivor_family_counts']}",
        f"- Failure family counts: {characteristics['failure_family_counts']}",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    output = run()
    report = format_report(output)
    out_path = Path("reports/survivor_funnel.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report)
    print(report)
