"""Systematic candidate generation: base features x windows x lags x
normalizations, registered as CandidateSignal records. Bounded explicitly
(via the `windows`/`lags`/`normalizations` arguments) to avoid uncontrolled
combinatorial explosion -- every dimension added here multiplies the trial
count that the multiple-testing correction in Phase 7-8 must account for.
"""

from __future__ import annotations

from signal_noise.signals.registry import CandidateSignal, SignalRegistry

# (family, feature_fn, base_params) for every feature that takes a window
# and/or lag parameter. `base_params` holds parameters that are NOT swept
# (e.g. `levels` for order-book features), so the sweep only varies window/lag.
_WINDOWED_FEATURES: list[tuple[str, str, dict]] = [
    ("orderbook", "order_book_imbalance", {"levels": 1}),
    ("orderbook", "order_book_imbalance", {"levels": 5}),
    ("orderflow", "rolling_signed_volume", {}),
    ("orderflow", "rolling_trade_count_imbalance", {}),
    ("volatility", "realized_volatility", {}),
    ("volatility", "realized_range", {}),
    ("toxicity", "order_flow_toxicity", {}),
]

# Point-wise features that don't take a window/lag at all -- registered once
# per normalization, not swept over windows/lags.
_POINTWISE_FEATURES: list[tuple[str, str, dict]] = [
    ("orderbook", "mid_price", {}),
    ("orderbook", "spread", {}),
    ("orderbook", "microprice", {}),
    ("liquidity", "total_depth", {"side": "bid", "levels": 5}),
    ("liquidity", "total_depth", {"side": "ask", "levels": 5}),
    ("liquidity", "depth_ratio", {"levels": 5}),
]

DEFAULT_WINDOWS = (10, 30, 100)
DEFAULT_NORMALIZATIONS = ("none", "zscore")


def generate_candidates(
    registry: SignalRegistry,
    *,
    windows: tuple[int, ...] = DEFAULT_WINDOWS,
    normalizations: tuple[str, ...] = DEFAULT_NORMALIZATIONS,
) -> list[str]:
    """Register the full systematic sweep and return the list of registered
    signal_ids. Windowed features get one candidate per (window,
    normalization) pair; pointwise features get one per normalization."""
    signal_ids: list[str] = []

    for family, feature_fn, base_params in _WINDOWED_FEATURES:
        for window in windows:
            for normalization in normalizations:
                params = {**base_params, "window": window}
                candidate = CandidateSignal(
                    family=family,
                    feature_fn=feature_fn,
                    params=params,
                    transform=normalization,
                )
                signal_ids.append(registry.register(candidate))

    for family, feature_fn, base_params in _POINTWISE_FEATURES:
        for normalization in normalizations:
            candidate = CandidateSignal(
                family=family,
                feature_fn=feature_fn,
                params=dict(base_params),
                transform=normalization,
            )
            signal_ids.append(registry.register(candidate))

    return signal_ids


def register_known_null_candidate(
    registry: SignalRegistry, *, seed: int = 0
) -> str:
    """Register a synthetic, deliberately-uninformative candidate: pure
    uniform random noise, uncorrelated with any real market data by
    construction. Its purpose is calibration -- if the statistical audit
    (DSR/PBO) doesn't reliably reject this candidate, the audit itself is
    broken, independent of how any real candidate performs."""
    candidate = CandidateSignal(
        family="synthetic_null",
        feature_fn="uniform_random_noise",
        params={"seed": seed},
        transform="identity",
        is_synthetic_null=True,
    )
    return registry.register(candidate)


def generate_full_registry(
    *,
    windows: tuple[int, ...] = DEFAULT_WINDOWS,
    normalizations: tuple[str, ...] = DEFAULT_NORMALIZATIONS,
    null_seeds: tuple[int, ...] = (0,),
) -> SignalRegistry:
    """Convenience entry point: build a fresh registry containing the full
    systematic sweep plus one or more known-null calibration candidates."""
    registry = SignalRegistry()
    generate_candidates(registry, windows=windows, normalizations=normalizations)
    for seed in null_seeds:
        register_known_null_candidate(registry, seed=seed)
    return registry
