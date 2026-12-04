"""Data-quality coverage report for the curated datasets.

Scans data/curated/**/*.parquet and measures, for every dataset and category:

- how many period cells actually hold a number (vs '--', blank or null)
- the coverage ratio (populated / total periods)
- the first and latest populated period

The point is to make silent gaps visible: INS series often stop being
updated mid-table, and the marts look complete because `not_null` tests
only see the rows that exist.

Usage:
    python -m ingestion.coverage                 # report, exit 0
    python -m ingestion.coverage --min-coverage 80   # exit 1 if any dataset below 80%
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import polars as pl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.registry import CURATED_DIR

REPORT_JSON = PROJECT_ROOT / "docs" / "coverage_report.json"

MONTHS_FR_EN = {
    "janvier": 1, "january": 1,
    "février": 2, "fevrier": 2, "february": 2,
    "mars": 3, "march": 3,
    "avril": 4, "april": 4,
    "mai": 5, "may": 5,
    "juin": 6, "june": 6,
    "juillet": 7, "july": 7,
    "août": 8, "aout": 8, "august": 8,
    "septembre": 9, "september": 9,
    "octobre": 10, "october": 10,
    "novembre": 11, "november": 11,
    "décembre": 12, "decembre": 12, "december": 12,
}

QUARTERS_EN = {
    "first": 1, "second": 4, "third": 7, "fourth": 10,
}


def parse_period_label(label: str) -> tuple[str, date] | None:
    """Parse a period column header into (period_type, date). Mirrors stg_ins_wide_long."""
    label = label.strip()
    if re.fullmatch(r"\d{4}", label):
        return ("annual", date(int(label), 1, 1))
    m = re.fullmatch(r"[Tt]([1-4])-(\d{4})", label)
    if m:
        return ("quarterly", date(int(m.group(2)), (int(m.group(1)) - 1) * 3 + 1, 1))
    m = re.fullmatch(r"(first|second|third|fourth)-quarter (\d{4})", label, re.IGNORECASE)
    if m:
        return ("quarterly", date(int(m.group(2)), QUARTERS_EN[m.group(1).lower()], 1))
    m = re.fullmatch(r"([^- ]+) (\d{4})", label)
    if m and m.group(1).lower() in MONTHS_FR_EN:
        return ("monthly", date(int(m.group(2)), MONTHS_FR_EN[m.group(1).lower()], 1))
    return None


def is_populated(value) -> bool:
    """A cell counts as populated only if it is a real number (not '--' etc.)."""
    if value is None:
        return False
    if isinstance(value, (int, float)):
        return not (isinstance(value, float) and math.isnan(value))
    s = str(value).strip()
    if not s or s == "--":
        return False
    try:
        float(s)
        return True
    except ValueError:
        return False


def report_wide(df: pl.DataFrame, relative_path: str) -> dict:
    """Coverage for INS wide tables: category column + one column per period."""
    # period_cols: list of (col_name, period_type_str, date_obj)
    period_cols = []
    for col in df.columns[1:]:
        parsed = parse_period_label(col)
        if parsed:
            period_type, pdate = parsed
            period_cols.append((col, period_type, pdate))
        else:
            return {"error": f"unrecognised period column {col!r}", "categories": []}

    categories = []
    for row in df.iter_rows(named=True):
        cat = str(row.get("category") or "").strip() or "(unnamed)"
        populated = [
            (label, pdate)
            for label, _ptype, pdate in period_cols
            if is_populated(row.get(label))
        ]
        total = len(period_cols)
        n = len(populated)
        if n:
            first = min(populated, key=lambda x: x[1])
            last = max(populated, key=lambda x: x[1])
            first_label, last_label = first[0], last[0]
            last_year = last[1].year
        else:
            first_label = last_label = None
            last_year = None
        categories.append({
            "category": cat,
            "populated_periods": n,
            "total_periods": total,
            "coverage_pct": round(100 * n / total, 1) if total else 0.0,
            "first_populated_period": first_label,
            "latest_populated_period": last_label,
            "latest_populated_year": last_year,
        })

    period_years = sorted({pdate.year for _, _ptype, pdate in period_cols})
    return {
        "shape": "wide",
        "categories": categories,
        "dataset_latest_populated_year": max(
            (c["latest_populated_year"] for c in categories if c["latest_populated_year"]),
            default=None,
        ),
        "period_years": period_years,
    }


def report_long(df: pl.DataFrame, value_col: str, group_cols: list[str], period_expr) -> dict:
    """Coverage for long-format tables (IMF, GDP): populated rows per group."""
    parts = []
    for (key, sub) in df.group_by(group_cols).__iter__():
        # Polars always returns a tuple for the group key
        key_tuple = key if isinstance(key, tuple) else (key,)
        label = " / ".join(str(v) for v in key_tuple)
        values = sub[value_col]
        populated = values.drop_nulls()
        n, total = populated.len(), values.len()
        non_numeric = 0
        for v in populated.to_list():
            if not is_populated(v):
                non_numeric += 1
        if isinstance(period_expr, str):
            periods = sub[period_expr].drop_nulls().to_list()
        else:
            periods = [period_expr(r) for r in sub.iter_rows(named=True)]
        parts.append({
            "category": label,
            "populated_periods": n - non_numeric,
            "total_periods": total,
            "coverage_pct": round(100 * (n - non_numeric) / total, 1) if total else 0.0,
            "first_populated_period": str(min(periods)) if periods else None,
            "latest_populated_period": str(max(periods)) if periods else None,
            "latest_populated_year": _year_of(max(periods)) if periods else None,
        })
    return {
        "shape": "long",
        "categories": parts,
        "dataset_latest_populated_year": max(
            (c["latest_populated_year"] for c in parts if c["latest_populated_year"]),
            default=None,
        ),
        "period_years": sorted({_year_of(str(r[period_expr])) for r in df.iter_rows(named=True) if r.get(period_expr)}),
    }


def _year_of(value) -> int | None:
    s = str(value)
    m = re.search(r"(\d{4})", s)
    if m:
        return int(m.group(1))
    return None


def classify_and_report(path: Path, relative_path: str) -> dict:
    df = pl.read_parquet(path)
    cols = df.columns

    if "category" in cols:
        return report_wide(df, relative_path)
    if "obs_value" in cols:  # IMF SDMX
        return report_long(df, "obs_value", ["indicator"], "time_period")
    if "series" in cols and "value" in cols and "period_date" in cols:  # BCT
        return report_long(df, "value", ["dataset", "series"], "period_date")
    if "value_mdt" in cols and "period" in cols:  # GDP value added
        return report_long(df, "value_mdt", ["industry"], "period")
    if "value_mdt" in cols and "quarter" in cols:  # GDP decomposition
        return report_long(df, "value_mdt", ["component"], "quarter")
    return {"error": f"unknown schema: {cols}", "categories": []}


def run(min_coverage: float | None = None) -> int:
    files = sorted(CURATED_DIR.rglob("*.parquet"))
    if not files:
        print(f"No parquet files found under {CURATED_DIR}. Run `python -m ingestion.pipeline` first.")
        return 1

    report = {"generated_for": str(len(files)) + " curated datasets", "datasets": {}}
    failures: list[tuple[str, float]] = []

    for path in files:
        rel = path.relative_to(PROJECT_ROOT).as_posix()
        try:
            entry = classify_and_report(path, rel)
        except Exception as exc:
            entry = {"error": str(exc), "categories": []}

        cats = entry.get("categories", [])
        if cats:
            mean_cov = sum(c["coverage_pct"] for c in cats) / len(cats)
            entry["mean_coverage_pct"] = round(mean_cov, 1)
            worst = min(cats, key=lambda c: c["coverage_pct"])
            entry["worst_category"] = {
                "name": worst["category"],
                "coverage_pct": worst["coverage_pct"],
            }
            if min_coverage is not None and mean_cov < min_coverage:
                failures.append((rel, mean_cov))
        report["datasets"][rel] = entry

    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- console summary -------------------------------------------------
    today = date.today()
    print(f"\nCoverage report — {len(files)} datasets (details: {REPORT_JSON.relative_to(PROJECT_ROOT)})\n")
    header = f"  {'dataset':60s} {'mean%':>6s} {'cats':>5s} {'latest yr':>9s}  flags"
    print(header)
    print("  " + "-" * (len(header) - 2))
    for rel, entry in report["datasets"].items():
        if entry.get("error"):
            print(f"  {rel:60s}  ERROR: {entry['error']}")
            continue
        cats = entry["categories"]
        mean_cov = entry.get("mean_coverage_pct", 0)
        latest = entry.get("dataset_latest_populated_year")
        flags = []
        if mean_cov < 50:
            flags.append("LOW-COVERAGE")
        if cats and mean_cov < 80:
            flags.append("PARTIAL")
        if latest and today.year - latest >= 3:
            flags.append(f"STALE (no data for {today.year - latest}y)")
        print(
            f"  {rel:60s} {mean_cov:>5.1f}% {len(cats):>5d} "
            f"{str(latest) if latest else '?':>9s}  {', '.join(flags)}"
        )

    if min_coverage is not None:
        if failures:
            print(f"\n{len(failures)} dataset(s) below {min_coverage}% mean coverage:")
            for rel, cov in failures:
                print(f"  - {rel}: {cov:.1f}%")
            return 1
        print(f"\nAll datasets have mean coverage >= {min_coverage}%.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Curated data coverage / completeness report.")
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=None,
        metavar="PCT",
        help="Fail (exit 1) if any dataset's mean coverage is below this percentage.",
    )
    args = parser.parse_args()
    sys.exit(run(min_coverage=args.min_coverage))


if __name__ == "__main__":
    main()
