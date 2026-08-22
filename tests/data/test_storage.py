import datetime as dt

import polars as pl
import pytest

from signal_noise.config import get_data_config
from signal_noise.data import storage


@pytest.fixture(autouse=True)
def _isolated_storage_root(tmp_path, monkeypatch):
    """Point the data config's storage_root at a temp dir for every test in
    this module, so tests never touch the real data/ lake."""
    cfg = get_data_config()
    monkeypatch.setattr(cfg, "storage_root", str(tmp_path))
    yield tmp_path


def test_write_and_read_partition_roundtrip():
    df = pl.DataFrame({"price": [100.0, 101.0], "qty": [1.0, 2.0]})
    date = dt.date(2026, 8, 22)

    path = storage.write_partition("clean", "BTCUSDT", date, df, hour=10)
    assert path.exists()

    read_back = storage.read_partition("clean", "BTCUSDT", date, hour=10)
    assert read_back.equals(df)


def test_write_partition_appends_new_files_not_overwrite():
    date = dt.date(2026, 8, 22)
    df1 = pl.DataFrame({"x": [1]})
    df2 = pl.DataFrame({"x": [2]})

    path1 = storage.write_partition("raw", "ETHUSDT", date, df1)
    path2 = storage.write_partition("raw", "ETHUSDT", date, df2)

    assert path1 != path2
    combined = storage.read_partition("raw", "ETHUSDT", date)
    assert sorted(combined["x"].to_list()) == [1, 2]


def test_write_partition_rejects_empty_dataframe():
    with pytest.raises(ValueError):
        storage.write_partition("raw", "BTCUSDT", dt.date(2026, 8, 22), pl.DataFrame())


def test_read_partition_returns_empty_when_no_files():
    result = storage.read_partition("features", "BTCUSDT", dt.date(2099, 1, 1))
    assert result.is_empty()


def test_unknown_layer_raises():
    with pytest.raises(ValueError):
        storage.write_partition(
            "nonexistent_layer", "BTCUSDT", dt.date(2026, 8, 22), pl.DataFrame({"x": [1]})
        )


def test_open_catalog_queries_written_partitions():
    date = dt.date(2026, 8, 22)
    df = pl.DataFrame({"price": [100.0, 200.0]})
    storage.write_partition("clean", "BTCUSDT", date, df, hour=10)

    con = storage.open_catalog()
    result = con.execute("SELECT symbol, date, price FROM clean ORDER BY price").fetchall()
    assert result == [("BTCUSDT", date, 100.0), ("BTCUSDT", date, 200.0)]


def test_open_catalog_skips_layers_with_no_files():
    con = storage.open_catalog()
    tables = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
    assert "signals" not in tables
