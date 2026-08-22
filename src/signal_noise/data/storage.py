"""Parquet partition writer/reader for the medallion-style data lake, plus a
DuckDB catalog that queries the Parquet partitions directly (no server).

Partition scheme (see docs/data.md and configs/data.yaml):
    <storage_root>/<layer>/symbol=<SYM>/date=<YYYY-MM-DD>/[hour=<HH>/]*.parquet
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import duckdb
import polars as pl

from signal_noise.config import get_data_config


def _partition_dir(layer: str, symbol: str, date: dt.date, hour: int | None = None) -> Path:
    cfg = get_data_config()
    if layer not in cfg.partitions:
        raise ValueError(f"unknown layer: {layer!r} (expected one of {list(cfg.partitions)})")
    root = Path(cfg.storage_root) / cfg.partitions[layer]
    parts = root / f"symbol={symbol.upper()}" / f"date={date:%Y-%m-%d}"
    if hour is not None:
        parts = parts / f"hour={hour:02d}"
    return parts


def write_partition(
    layer: str,
    symbol: str,
    date: dt.date,
    df: pl.DataFrame,
    *,
    hour: int | None = None,
    file_stem: str = "part",
) -> Path:
    """Write `df` as one Parquet file under the layer's partition directory.
    Each call writes a new file (append-only) rather than overwriting."""
    if df.is_empty():
        raise ValueError("refusing to write an empty DataFrame partition")

    partition_dir = _partition_dir(layer, symbol, date, hour)
    partition_dir.mkdir(parents=True, exist_ok=True)

    existing = len(list(partition_dir.glob(f"{file_stem}_*.parquet")))
    out_path = partition_dir / f"{file_stem}_{existing:05d}.parquet"
    df.write_parquet(out_path)
    return out_path


def read_partition(
    layer: str,
    symbol: str,
    date: dt.date,
    *,
    hour: int | None = None,
) -> pl.DataFrame:
    """Read every Parquet file under one partition directory as a single
    concatenated DataFrame. Returns an empty DataFrame if nothing is written yet."""
    partition_dir = _partition_dir(layer, symbol, date, hour)
    files = sorted(partition_dir.glob("*.parquet"))
    if not files:
        return pl.DataFrame()
    return pl.concat([pl.read_parquet(f) for f in files], how="vertical_relaxed")


def layer_glob(layer: str) -> str:
    """A glob pattern covering every partition file in a layer, for DuckDB."""
    cfg = get_data_config()
    if layer not in cfg.partitions:
        raise ValueError(f"unknown layer: {layer!r} (expected one of {list(cfg.partitions)})")
    root = Path(cfg.storage_root) / cfg.partitions[layer]
    return str(root / "**" / "*.parquet")


def open_catalog(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    """A DuckDB connection with one view per data-lake layer, each reading
    directly from that layer's Parquet partitions (Hive-style symbol/date
    partition columns are exposed automatically via `hive_partitioning=1`).
    Views over layers with no files yet are simply unqueryable until data exists.
    """
    con = duckdb.connect(database=":memory:", read_only=False)
    cfg = get_data_config()
    for layer in cfg.partitions:
        pattern = layer_glob(layer)
        if not _has_any_files(pattern):
            continue
        escaped_pattern = pattern.replace("'", "''")
        con.execute(
            f"""
            CREATE OR REPLACE VIEW {layer} AS
            SELECT * FROM read_parquet('{escaped_pattern}', hive_partitioning=1, union_by_name=true)
            """
        )
    return con


def _has_any_files(glob_pattern: str) -> bool:
    import glob as glob_module

    return len(glob_module.glob(glob_pattern, recursive=True)) > 0
