"""Real capture of Binance public market data: a REST order-book snapshot
bootstrap plus a live diff-depth + trade WebSocket subscription, written to
an append-only, immutable raw Parquet partition.

No API key is required for this data (public market data endpoints).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any

import httpx
import pyarrow as pa
import pyarrow.parquet as pq
import websockets

from signal_noise.config import get_data_config
from signal_noise.data.schema import DepthDiff, DepthSnapshot, Trade
from signal_noise.logging_setup import configure_logging, get_logger

logger = get_logger(__name__)


def _now_ms() -> int:
    return int(time.time() * 1000)


async def fetch_snapshot(symbol: str) -> DepthSnapshot:
    cfg = get_data_config()
    url = f"{cfg.rest_base_url}/api/v3/depth"
    params: dict[str, str | int] = {"symbol": symbol.upper(), "limit": cfg.snapshot_limit}
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        payload = resp.json()

    return DepthSnapshot(
        symbol=symbol.upper(),
        last_update_id=payload["lastUpdateId"],
        bids=[(float(p), float(q)) for p, q in payload["bids"]],
        asks=[(float(p), float(q)) for p, q in payload["asks"]],
        captured_at_ms=_now_ms(),
    )


def _stream_url(symbol: str) -> str:
    cfg = get_data_config()
    sym = symbol.lower()
    depth_stream = f"{sym}@depth@{cfg.depth_update_speed}"
    trade_stream = f"{sym}@trade"
    return f"{cfg.ws_base_url}/stream?streams={depth_stream}/{trade_stream}"


def _parse_message(raw: str) -> DepthDiff | Trade | None:
    outer = json.loads(raw)
    data = outer.get("data", outer)
    event_type = data.get("e")
    captured_at_ms = _now_ms()

    if event_type == "depthUpdate":
        return DepthDiff(
            symbol=data["s"],
            event_time_ms=data["E"],
            first_update_id=data["U"],
            final_update_id=data["u"],
            bids=[(float(p), float(q)) for p, q in data.get("b", [])],
            asks=[(float(p), float(q)) for p, q in data.get("a", [])],
            captured_at_ms=captured_at_ms,
        )
    if event_type == "trade":
        return Trade(
            symbol=data["s"],
            trade_id=data["t"],
            price=float(data["p"]),
            quantity=float(data["q"]),
            trade_time_ms=data["T"],
            is_buyer_maker=data["m"],
            captured_at_ms=captured_at_ms,
        )
    return None


def _raw_partition_dir(symbol: str, event_time_ms: int) -> Path:
    cfg = get_data_config()
    import datetime as dt

    ts = dt.datetime.fromtimestamp(event_time_ms / 1000, tz=dt.UTC)
    root = Path(cfg.storage_root) / cfg.partitions["raw"]
    return root / f"symbol={symbol.upper()}" / f"date={ts:%Y-%m-%d}" / f"hour={ts:%H}"


def _write_raw_parquet(symbol: str, kind: str, records: list[dict[str, Any]]) -> Path | None:
    if not records:
        return None
    partition_dir = _raw_partition_dir(symbol, records[0]["captured_at_ms"])
    partition_dir.mkdir(parents=True, exist_ok=True)
    out_path = partition_dir / f"{kind}_{records[0]['captured_at_ms']}.parquet"
    table = pa.Table.from_pylist(records)
    pq.write_table(table, out_path)
    return out_path


async def capture(symbol: str, duration_seconds: float, dry_run: bool = False) -> dict[str, Any]:
    """Capture `duration_seconds` of live depth diffs + trades for `symbol`,
    plus one bootstrap REST snapshot. Writes raw Parquet unless `dry_run`.
    Returns a summary dict with counts and any written file paths."""
    cfg = get_data_config()
    logger.info("capture_start", symbol=symbol, duration_seconds=duration_seconds, dry_run=dry_run)

    diffs: list[DepthDiff] = []
    trades: list[Trade] = []

    url = _stream_url(symbol)
    deadline = time.monotonic() + duration_seconds
    backoff = cfg.reconnect_initial_backoff_seconds

    # Binance's documented bootstrap procedure (see
    # signal_noise.lob.reconstruction module docstring) requires the diff
    # stream to already be connected -- and therefore buffering updates --
    # *before* the REST snapshot is fetched. Fetching the snapshot first (as
    # an earlier version of this function did) leaves a gap between
    # snapshot.last_update_id and the first observed diff, which is exactly
    # the connection-handshake latency: every update in that window is
    # silently lost and LOB replay cannot bootstrap from the snapshot at all.
    snapshot: DepthSnapshot | None = None

    while time.monotonic() < deadline:
        try:
            async with websockets.connect(url, open_timeout=10) as ws:
                backoff = cfg.reconnect_initial_backoff_seconds
                if snapshot is None:
                    snapshot = await fetch_snapshot(symbol)
                    logger.info(
                        "snapshot_fetched",
                        symbol=symbol,
                        last_update_id=snapshot.last_update_id,
                        n_bids=len(snapshot.bids),
                        n_asks=len(snapshot.asks),
                    )
                while time.monotonic() < deadline:
                    remaining = deadline - time.monotonic()
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=min(remaining, 5.0))
                    except TimeoutError:
                        continue
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8")
                    parsed = _parse_message(raw)
                    if isinstance(parsed, DepthDiff):
                        diffs.append(parsed)
                    elif isinstance(parsed, Trade):
                        trades.append(parsed)
        except (websockets.ConnectionClosed, OSError) as exc:
            logger.warning("ws_reconnect", symbol=symbol, error=str(exc), backoff=backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, cfg.reconnect_max_backoff_seconds)

    logger.info("capture_end", symbol=symbol, n_diffs=len(diffs), n_trades=len(trades))

    if snapshot is None:
        raise RuntimeError(
            f"never established a WebSocket connection for {symbol} within "
            f"{duration_seconds}s; no snapshot was fetched"
        )

    written_paths: list[str] = []
    if not dry_run:
        snapshot_path = _write_raw_parquet(
            symbol,
            "snapshot",
            [
                {
                    "symbol": snapshot.symbol,
                    "last_update_id": snapshot.last_update_id,
                    "bids": json.dumps(snapshot.bids),
                    "asks": json.dumps(snapshot.asks),
                    "captured_at_ms": snapshot.captured_at_ms,
                }
            ],
        )
        if snapshot_path:
            written_paths.append(str(snapshot_path))

        diff_path = _write_raw_parquet(
            symbol,
            "depth_diff",
            [
                {
                    "symbol": d.symbol,
                    "event_time_ms": d.event_time_ms,
                    "first_update_id": d.first_update_id,
                    "final_update_id": d.final_update_id,
                    "bids": json.dumps(d.bids),
                    "asks": json.dumps(d.asks),
                    "captured_at_ms": d.captured_at_ms,
                }
                for d in diffs
            ],
        )
        if diff_path:
            written_paths.append(str(diff_path))

        trade_path = _write_raw_parquet(
            symbol,
            "trade",
            [
                {
                    "symbol": t.symbol,
                    "trade_id": t.trade_id,
                    "price": t.price,
                    "quantity": t.quantity,
                    "trade_time_ms": t.trade_time_ms,
                    "is_buyer_maker": t.is_buyer_maker,
                    "captured_at_ms": t.captured_at_ms,
                }
                for t in trades
            ],
        )
        if trade_path:
            written_paths.append(str(trade_path))

    return {
        "symbol": symbol,
        "n_snapshots": 1,
        "n_diffs": len(diffs),
        "n_trades": len(trades),
        "written_paths": written_paths,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture Binance public L2 depth + trades.")
    parser.add_argument("--symbol", required=True, help="e.g. BTCUSDT")
    parser.add_argument("--duration", type=float, default=30.0, help="Capture duration in seconds")
    parser.add_argument("--dry-run", action="store_true", help="Do not write Parquet output")
    args = parser.parse_args()

    configure_logging()
    summary = asyncio.run(capture(args.symbol, args.duration, dry_run=args.dry_run))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
