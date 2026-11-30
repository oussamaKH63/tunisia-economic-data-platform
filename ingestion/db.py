"""Load curated parquet files into PostgreSQL.

Tables land in the 'raw' schema, one per dataset, named after the
parquet file (without extension), prefixed by nothing else.

Usage:
    python -m ingestion.db             # load everything
    python -m ingestion.db --sector gdp
    python -m ingestion.db --drop       # recreate the raw schema first
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import polars as pl
import psycopg2
from psycopg2 import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.registry import CURATED_DIR


# Polars dtype -> Postgres type mapping.
_PG_TYPES = {
    pl.Int8: "smallint",
    pl.Int16: "smallint",
    pl.Int32: "integer",
    pl.Int64: "bigint",
    pl.UInt8: "smallint",
    pl.UInt16: "integer",
    pl.UInt32: "bigint",
    pl.UInt64: "bigint",
    pl.Float32: "real",
    pl.Float64: "double precision",
    pl.Boolean: "boolean",
    pl.Date: "date",
    pl.Datetime: "timestamp",
    pl.Utf8: "text",
    pl.String: "text",
}


def _pg_type(dtype) -> str:
    # Try direct lookup first, then base type (handles time units/zones).
    if dtype in _PG_TYPES:
        return _PG_TYPES[dtype]
    try:
        base = dtype.base_type()
        if base in _PG_TYPES:
            return _PG_TYPES[base]
    except AttributeError:
        pass
    return "text"


def _table_name(path: Path) -> str:
    return path.stem


def _connect():
    return psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5434")),
        dbname=os.environ.get("POSTGRES_DB", "tunisia_economy"),
        user=os.environ.get("POSTGRES_USER", "tunisia"),
        password=os.environ.get("POSTGRES_PASSWORD", "tunisia_dev"),
    )


def _load_env_file() -> None:
    """Read the project .env into os.environ (without overwriting)."""
    env_file = PROJECT_ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def _ensure_schema(conn, drop: bool) -> None:
    with conn.cursor() as cur:
        if drop:
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS raw CASCADE"))
        cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS raw"))
    conn.commit()


def _create_table(conn, name: str, df: pl.DataFrame) -> list[str]:
    cols_sql = sql.SQL(", ").join(
        sql.SQL("{} {}").format(
            sql.Identifier(col), sql.SQL(_pg_type(dtype))
        )
        for col, dtype in df.schema.items()
    )
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("DROP TABLE IF EXISTS raw.{} CASCADE").format(sql.Identifier(name))
        )
        cur.execute(
            sql.SQL("CREATE TABLE raw.{} ({})").format(
                sql.Identifier(name), cols_sql
            )
        )
    cols = [f'"{c}"' for c in df.columns]
    placeholders = ", ".join(["%s"] * len(cols))
    rows = [
        tuple(
            None if v is None else
            (v.isoformat() if hasattr(v, "isoformat") else v)
            for v in row
        )
        for row in df.iter_rows()
    ]
    with conn.cursor() as cur:
        cur.executemany(
            f'INSERT INTO raw."{name}" ({", ".join(cols)}) '
            f"VALUES ({placeholders})",
            rows,
        )
    conn.commit()
    return cols


def load(sectors: list[str] | None = None, drop: bool = False) -> bool:
    _load_env_file()
    conn = _connect()

    try:
        _ensure_schema(conn, drop)

        # Find all parquet files.
        files = [
            p for p in sorted(CURATED_DIR.rglob("*.parquet"))
            if not sectors or p.parent.name in sectors
        ]

        if not files:
            print("No parquet files found to load.")
            return True

        print(f"Loading {len(files)} datasets into Postgres (schema 'raw')...")
        ok, failed = 0, 0

        for path in files:
            name = _table_name(path)
            try:
                df = pl.read_parquet(path)
                _create_table(conn, name, df)
                print(f"  [OK] raw.{name:50s} {df.height:>6} rows")
                ok += 1
            except Exception as exc:
                print(f"  [FAIL] {name}: {exc}")
                conn.rollback()
                failed += 1

        print(f"\n{ok}/{ok + failed} tables loaded.")
        return failed == 0
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Load curated parquet into Postgres.")
    parser.add_argument("--sector", nargs="+", help="Only load these sectors.")
    parser.add_argument("--drop", action="store_true", help="Drop and recreate the raw schema first.")
    args = parser.parse_args()
    sys.exit(0 if load(sectors=args.sector, drop=args.drop) else 1)


if __name__ == "__main__":
    main()
