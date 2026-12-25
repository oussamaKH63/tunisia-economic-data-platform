"""Readers for the quarterly GDP Excel workbooks (INS, 'VA_PIB_Croissance_*').

The workbooks follow a fixed layout:

Sheet 'PIB prix 2015' (value-added by industry):
    - Rows 1-2: title and base-year note.
    - Row 3: column header (period labels such as 'T1-2020', '2020').
    - Column 1: industry name.
    - Columns 2+: quarterly or annual value added in millions of dinars.

Sheet 'Décomposition du PIB' (GDP decomposition):
    - Rows 1-3: title and unit note.
    - Row 4: column header.
    - Column 1: quarter start date (datetime).
    - Columns 2-6: GDP, domestic demand, trade balance, exports, imports.
"""

from pathlib import Path

import polars as pl


_GDP_SHEET = "PIB prix 2015"
_DECOMP_SHEET = "Décomposition du PIB"

_MONTH_MAP = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
    "juillet": 7, "août": 8, "septembre": 9, "octobre": 10, "novembre": 11,
    "décembre": 12,
}


def _parse_period(label) -> str | None:
    """Convert a column label into an ISO period string.

    'T1-2020' -> '2020-Q1'  (quarter)
    2020.0    -> '2020'     (annual aggregate, float from Excel)
    '2020'    -> '2020'
    """
    if label is None:
        return None
    text = str(label).strip()
    if not text:
        return None
    # Quarter: "T1-2020", "T2-2021", etc.
    if text.startswith("T") and "-" in text:
        quarter, year = text.split("-", 1)
        return f"{year.strip()}-Q{quarter[1:]}"
    # Annual: "2020" or "2020.0" (Excel stores years as floats).
    try:
        year = int(float(text))
        if 1900 <= year <= 2100:
            return str(year)
    except ValueError:
        pass
    return None


def _next_quarter(period: str) -> str:
    year, quarter = int(period[:4]), int(period[-1])
    return f"{year + 1}-Q1" if quarter == 4 else f"{year}-Q{quarter + 1}"


def _repair_periods(periods: list[str | None]) -> list[str | None]:
    """Correct a repeated quarter label from its position in the header.

    INS publishes the 2023-Q3 column as 'T3-2022'. A repeated label is
    replaced by the quarter following the previous quarterly column, but only
    if that quarter is otherwise absent; any other repeat raises.
    """
    repaired: list[str | None] = []
    previous_quarter = None
    for period in periods:
        if period is not None and period in repaired:
            expected = _next_quarter(previous_quarter) if "-Q" in period else None
            if expected is None or expected in periods or expected in repaired:
                raise ValueError(f"Ambiguous repeated period label {period!r}")
            period = expected
        if period is not None and "-Q" in period:
            previous_quarter = period
        repaired.append(period)
    return repaired


def read_gdp_value_added(file_path: str | Path) -> pl.DataFrame:
    """Read the value-added-by-industry sheet.

    Returns a long DataFrame with columns:
        industry, period, is_quarter, value_mdt (millions of dinars).
    """
    raw = pl.read_excel(file_path, sheet_name=_GDP_SHEET, has_header=False)

    # Row 3 (index 2) holds the period labels; column 0 is the industry.
    periods = _repair_periods([_parse_period(v) for v in raw.row(2)])
    headers = ["industry"] + [
        p if p is not None else f"column_{i}"
        for i, p in enumerate(periods[1:], start=1)
    ]

    data = raw.slice(3)

    # The sheet stacks three blocks under the same industry names: the
    # value-added levels (what we want), then annual growth, then quarterly
    # growth, each introduced by a 'Variation en glissement ...' sub-header
    # row. Keep only the levels block so growth rates don't overwrite them.
    for index, row in enumerate(data.iter_rows()):
        first = row[0]
        if first is not None and str(first).strip().startswith("Variation en glissement"):
            data = data.slice(0, index)
            break

    data.columns = headers

    data = data.filter(
        pl.col("industry").is_not_null()
        & (pl.col("industry").str.strip_chars() != "")
    )

    long = data.unpivot(
        index="industry",
        variable_name="period",
        value_name="value_mdt",
    )

    # Keep only real period labels (YYYY or YYYY-Qn).
    long = long.filter(pl.col("period").str.contains(r"^\d{4}(-Q\d)?$"))

    return long.with_columns(
        pl.col("value_mdt").cast(pl.Float64, strict=False),
        is_quarter=pl.col("period").str.contains(r"-Q\d$"),
    )


def read_gdp_decomposition(file_path: str | Path) -> pl.DataFrame:
    """Read the GDP decomposition sheet.

    Returns a long DataFrame with columns:
        quarter (date), component, value_mdt (millions of dinars).
    """
    raw = pl.read_excel(file_path, sheet_name=_DECOMP_SHEET, has_header=False)

    # Row 3 (index 2) holds the component names; column 0 is the quarter.
    components = [
        str(v).strip() if v is not None else f"column_{i}"
        for i, v in enumerate(raw.row(2))
    ]
    headers = ["quarter"] + components[1:]

    data = raw.slice(3)
    data.columns = headers

    data = data.filter(
        pl.col("quarter").is_not_null()
        & (pl.col("quarter").str.strip_chars() != "")
    )

    long = data.unpivot(
        index="quarter",
        variable_name="component",
        value_name="value_mdt",
    )

    return long.with_columns(
        pl.col("quarter").str.strip_chars()
        .str.to_date("%Y-%m-%d %H:%M:%S")
        .alias("quarter"),
        pl.col("value_mdt").cast(pl.Float64),
    ).drop_nulls(["value_mdt"])


def read_gdp_workbook(file_path: str | Path) -> dict[str, pl.DataFrame]:
    """Read both sheets of a GDP workbook."""
    return {
        "value_added": read_gdp_value_added(file_path),
        "decomposition": read_gdp_decomposition(file_path),
    }
