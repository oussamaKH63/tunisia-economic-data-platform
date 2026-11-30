"""Validate every GDP workbook through both readers."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.ins_xlsx import read_gdp_value_added, read_gdp_decomposition

GDP_DIR = PROJECT_ROOT / "data" / "raw" / "ins" / "gdp"

for f in sorted(GDP_DIR.glob("*.xlsx")):
    va = read_gdp_value_added(f)
    dec = read_gdp_decomposition(f)
    industries = va["industry"].n_unique()
    q = va.filter(va["is_quarter"])["period"].n_unique()
    a = va.filter(~va["is_quarter"])["period"].n_unique()
    print(
        f"{f.name}: va rows={va.height} industries={industries} "
        f"quarters={q} years={a} | dec rows={dec.height} "
        f"quarters={dec['quarter'].n_unique()} nulls={dec['value_mdt'].null_count()}"
    )
