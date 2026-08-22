"""Message schemas for captured market data.

These models mirror Binance's public REST/WebSocket payload shapes as closely
as possible so that capture can validate and normalize on ingest, rather than
carrying raw untyped JSON further down the pipeline.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

PriceLevel = tuple[float, float]  # (price, quantity)


class DepthSnapshot(BaseModel):
    """A REST order-book snapshot (`GET /api/v3/depth`), used to bootstrap
    LOB reconstruction before diffs are applied."""

    symbol: str
    last_update_id: int
    bids: list[PriceLevel]
    asks: list[PriceLevel]
    # capture-side receipt timestamp (epoch milliseconds), not exchange-provided.
    captured_at_ms: int

    @field_validator("bids", "asks")
    @classmethod
    def _levels_must_be_nonnegative(cls, levels: list[PriceLevel]) -> list[PriceLevel]:
        for price, qty in levels:
            if price < 0 or qty < 0:
                raise ValueError(f"negative price/qty in level: ({price}, {qty})")
        return levels


class DepthDiff(BaseModel):
    """A single `depthUpdate` event from the diff-depth WebSocket stream."""

    symbol: str
    event_time_ms: int = Field(..., description="Binance 'E' field")
    first_update_id: int = Field(..., description="Binance 'U' field")
    final_update_id: int = Field(..., description="Binance 'u' field")
    bids: list[PriceLevel]
    asks: list[PriceLevel]
    # capture-side receipt timestamp (epoch milliseconds).
    captured_at_ms: int


class Trade(BaseModel):
    """A single aggregate/raw trade event from the trade WebSocket stream."""

    symbol: str
    trade_id: int
    price: float
    quantity: float
    trade_time_ms: int
    is_buyer_maker: bool
    captured_at_ms: int


class DataQualityReport(BaseModel):
    """Summary of validation checks run over one captured session/partition."""

    symbol: str
    start_ms: int
    end_ms: int
    n_snapshots: int
    n_diffs: int
    n_trades: int
    n_sequence_gaps: int
    n_duplicate_events: int
    n_timestamp_violations: int
    max_clock_skew_ms: int
    gap_details: list[dict] = Field(default_factory=list)

    @property
    def duration_seconds(self) -> float:
        return (self.end_ms - self.start_ms) / 1000.0

    @property
    def is_clean(self) -> bool:
        return (
            self.n_sequence_gaps == 0
            and self.n_duplicate_events == 0
            and self.n_timestamp_violations == 0
        )
