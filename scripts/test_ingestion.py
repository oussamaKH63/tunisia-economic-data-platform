"""Smoke-test every ingestion reader against the real data files."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion import (
    read_gdp_decomposition,
    read_gdp_value_added,
    read_imf_sdmx,
    read_ins_csv,
)

DATA = PROJECT_ROOT / "data" / "raw" / "ins"

checks = []


def check(name, condition, detail=""):
    checks.append((name, condition, detail))
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name} {detail}")


# --- CSV reader (agriculture sector) ---
df = read_ins_csv(DATA / "agriculture" / "Livestock number.csv")
check("csv: reads rows", df.height > 0, f"rows={df.height}")
check("csv: has category column", "category" in df.columns)

# --- XLSX readers (GDP) ---

# Skip the value-mdt dtype check until polars reports types post-cast.
import polars as pl  # noqa: E402

gdp_file = DATA / "gdp" / "VA_PIB_Croissance_T4_2025.xlsx"

va = read_gdp_value_added(gdp_file)
check("gdp va: reads rows", va.height > 0, f"rows={va.height}")
check(
    "gdp va: columns",
    set(va.columns) >= {"industry", "period", "is_quarter", "value_mdt"},
    str(va.columns),
)
check(
    "gdp va: has quarterly and annual periods",
    va["is_quarter"].sum() > 0 and (~va["is_quarter"]).sum() > 0,
    f"q={va['is_quarter'].sum()}, a={(~va['is_quarter']).sum()}",
)
check(
    "gdp va: values numeric",
    va["value_mdt"].dtype == pl.Float64,
    f"dtype={va['value_mdt'].dtype}",
)

dec = read_gdp_decomposition(gdp_file)
check("gdp dec: reads rows", dec.height > 0, f"rows={dec.height}")
check(
    "gdp dec: columns",
    set(dec.columns) >= {"quarter", "component", "value_mdt"},
    str(dec.columns),
)
check(
    "gdp dec: 5 components",
    dec["component"].n_unique() == 5,
    f"components={dec['component'].unique().to_list()}",
)

# --- SDMX reader (all XML files) ---

for xml in sorted((DATA / "trade").glob("*.xml")) + sorted((DATA / "labor").glob("*.xml")):
    try:
        s = read_imf_sdmx(xml)
        check(
            f"sdmx {xml.name}",
            s.height > 0 and "obs_value" in s.columns and "indicator" in s.columns,
            f"rows={s.height}, indicators={s['indicator'].n_unique()}",
        )
    except Exception as e:
        check(f"sdmx {xml.name}", False, str(e)[:150])

# Summary
failed = [c for c in checks if not c[1]]
print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
if failed:
    sys.exit(1)
