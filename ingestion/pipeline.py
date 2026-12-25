"""Ingest every raw file and write normalised parquet to data/curated/.

Directory layout after a full run:

    data/curated/
    ├── agriculture/
    │   ├── agricultural_product_harvested.parquet
    │   ├── aquaculture.parquet
    │   └── ...
    ├── education/
    ├── gdp/
    │   ├── gdp_value_added.parquet    (all workbooks merged)
    │   └── gdp_decomposition.parquet  (all workbooks merged)
    ├── health/
    ├── infrastructure/
    ├── labor/
    ├── pci/
    ├── social/
    ├── tourism/
    └── trade/

Usage:
    python -m ingestion.pipeline              # ingest everything
    python -m ingestion.pipeline --sector gdp # one sector only
    python -m ingestion.pipeline --dry-run    # show what would run
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path
from typing import NamedTuple

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.registry import (
    CURATED_DIR,
    GDPDecomposition,
    GDPValueAdded,
    IMFSdmx,
    INSCsv,
    RAW_DIR,
    curated_output_dir,
    reader_for,
    sector_of,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slug(name: str) -> str:
    """Turn a file name into a safe, lowercase snake_case slug."""
    name = name.lower()
    # Remove accented characters (best-effort ASCII fold)
    for src, dst in [
        ("é", "e"), ("è", "e"), ("ê", "e"), ("à", "a"), ("â", "a"),
        ("ù", "u"), ("û", "u"), ("î", "i"), ("ô", "o"), ("ç", "c"),
    ]:
        name = name.replace(src, dst)
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


def _workbook_vintage(path: Path) -> tuple[int, int]:
    """(year, quarter) of a GDP workbook, e.g. '..._T3_2026.xlsx' -> (2026, 3)."""
    match = re.search(r"T([1-4])[ _-](\d{4})$", path.stem)
    if match is None:
        raise ValueError(f"No Tn_YYYY release in workbook name: {path.name}")
    return int(match.group(2)), int(match.group(1))


def _write_parquet(df: pl.DataFrame, dest: Path, label: str) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(dest)
    return df.height


# ---------------------------------------------------------------------------
# Task model
# ---------------------------------------------------------------------------

class Task(NamedTuple):
    source: Path
    output: Path
    reader_class: type
    # For multi-sheet readers like GDP, 'extra_output' holds the second sheet.
    extra_output: Path | None = None
    extra_reader_class: type | None = None


def _build_tasks(sectors: list[str] | None) -> list[Task]:
    tasks: list[Task] = []

    # GDP xlsx: collect all workbooks; both sheets get merged across files.
    gdp_dir = RAW_DIR / "gdp"
    if not sectors or "gdp" in sectors:
        gdp_files = list(gdp_dir.glob("*.xlsx"))
        if gdp_files:
            tasks.append(Task(
                source=None,          # sentinel: multiple inputs
                output=curated_output_dir("gdp") / "gdp_value_added.parquet",
                reader_class=GDPValueAdded,
                extra_output=curated_output_dir("gdp") / "gdp_decomposition.parquet",
                extra_reader_class=GDPDecomposition,
                # Store file list in a subclass attribute via a closure approach
            ))

    # Everything else: one parquet per raw file.
    for path in sorted(RAW_DIR.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() == ".xlsx":
            continue  # handled above

        sec = sector_of(path)
        if sectors and sec not in sectors:
            continue

        rc, kwargs = reader_for(path)
        if rc is None:
            continue

        slug = _slug(path.stem)
        out_dir = curated_output_dir(sec)
        out_path = out_dir / f"{slug}.parquet"
        tasks.append(Task(source=path, output=out_path, reader_class=rc))

    return tasks


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

def _run_gdp(
    task: Task,
    dry_run: bool,
) -> list[tuple[str, int, str]]:
    """Merge all GDP workbooks into two parquet files."""
    results = []
    try:
        # Oldest release first, so the newest one wins the dedup below.
        gdp_files = sorted((RAW_DIR / "gdp").glob("*.xlsx"), key=_workbook_vintage)
    except ValueError as exc:
        return [("gdp", 0, f"ERROR: {exc}")]

    if dry_run:
        for f in gdp_files:
            results.append((f.name, 0, "dry-run"))
        return results

    va_frames, dec_frames = [], []
    for f in gdp_files:
        try:
            va_frames.append(
                task.reader_class.reader(f).with_columns(
                    pl.lit(f.stem).alias("source_file")
                )
            )
            dec_frames.append(
                task.extra_reader_class.reader(f).with_columns(
                    pl.lit(f.stem).alias("source_file")
                )
            )
        except Exception as exc:
            results.append((f.name, 0, f"ERROR: {exc}"))

    if va_frames:
        # Use the most recent workbook's data where periods overlap.
        va_all = pl.concat(va_frames).unique(
            subset=["industry", "period", "is_quarter"],
            keep="last",
            maintain_order=True,
        )
        n = _write_parquet(va_all, task.output, "gdp_value_added")
        results.append((task.output.name, n, "ok"))

    if dec_frames:
        dec_all = pl.concat(dec_frames).unique(
            subset=["quarter", "component"], keep="last", maintain_order=True
        )
        n = _write_parquet(dec_all, task.extra_output, "gdp_decomposition")
        results.append((task.extra_output.name, n, "ok"))

    return results


def _run_task(task: Task, dry_run: bool) -> tuple[str, int, str]:
    label = task.source.name if task.source else task.output.name

    if dry_run:
        return (label, 0, "dry-run")

    try:
        df = task.reader_class.reader(task.source)
        n = _write_parquet(df, task.output, label)
        return (label, n, "ok")
    except Exception as exc:
        return (label, 0, f"ERROR: {exc}")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run(sectors: list[str] | None = None, dry_run: bool = False) -> bool:
    """Run the pipeline. Returns True if all tasks succeeded."""
    tasks = _build_tasks(sectors)
    results: list[tuple[str, int, str]] = []

    t0 = time.monotonic()
    for task in tasks:
        if task.source is None:
            # GDP multi-file task
            results.extend(_run_gdp(task, dry_run))
        else:
            results.append(_run_task(task, dry_run))

    elapsed = time.monotonic() - t0

    # Report
    ok = sum(1 for _, _, s in results if s in ("ok", "dry-run"))
    err = [(name, msg) for name, _, msg in results if msg.startswith("ERROR")]

    print(f"\n{'DRY RUN - ' if dry_run else ''}Pipeline finished in {elapsed:.1f}s")
    print(f"  {ok}/{len(results)} datasets written")
    for name, msg in err:
        print(f"  [FAIL] {name}: {msg}")

    if not dry_run:
        for name, rows, status in results:
            icon = "[OK]" if status == "ok" else "[FAIL]" if status.startswith("ERROR") else "~~~"
            print(f"  {icon} {name:60s}  {rows:>6} rows")

    return len(err) == 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest raw data to curated parquet.")
    parser.add_argument(
        "--sector",
        nargs="+",
        metavar="SECTOR",
        help="Only process these sectors (e.g. --sector gdp labor trade).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would run without writing any files.",
    )
    args = parser.parse_args()

    success = run(sectors=args.sector, dry_run=args.dry_run)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
