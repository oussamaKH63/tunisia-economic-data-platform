"""Reader for IMF SDMX 2.1 structure-specific data files (the *.xml files).

These files (BOP6, EMP, UEM, CGD, EXD, IIP6, MET) share one layout:

    <message:StructureSpecificData>
      <message:Header>...</message:Header>
      <message:DataSet>
        <Series DATA_DOMAIN="..." REF_AREA="TN" INDICATOR="..."
                 COUNTERPART_AREA="..." FREQ="..." UNIT_MULT="..."/>
          <Obs TIME_PERIOD="2011" OBS_VALUE="3140"/>
          ...
      </message:DataSet>
    </message:StructureSpecificData>

Each Series carries the dimension attributes; each Obs is one
observation of that series.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

import polars as pl


def read_imf_sdmx(file_path: str | Path) -> pl.DataFrame:
    """Parse an IMF SDMX 2.1 structure-specific XML file.

    Returns a long DataFrame with one row per observation:
        - every Series attribute becomes a column (data_domain,
          indicator, freq, counterpart_area, unit_mult, ...)
        - plus 'time_period' and 'obs_value'.
    """
    file_path = Path(file_path)
    root = ET.parse(file_path).getroot()

    rows = []

    for series in root.iter("Series"):
        attrs = dict(series.attrib)
        for obs in series.iter("Obs"):
            row = dict(attrs)
            row.update(obs.attrib)
            rows.append(row)

    if not rows:
        raise ValueError(f"No Series/Obs elements found in {file_path}")

    df = pl.DataFrame(rows, infer_schema_length=None)

    # Normalise column names to snake_case.
    rename = {}
    for col in df.columns:
        lower = col.lower()
        if lower == "time_period":
            rename[col] = "time_period"
        elif lower == "obs_value":
            rename[col] = "obs_value"
        elif lower == "data_domain":
            rename[col] = "data_domain"
        elif lower == "indicator":
            rename[col] = "indicator"
        elif lower == "counterpart_area":
            rename[col] = "counterpart_area"
        elif lower == "freq":
            rename[col] = "freq"
        elif lower == "unit_mult":
            rename[col] = "unit_mult"
    df = df.rename(rename)

    # Type conversions.
    obs_value = pl.col("obs_value")
    if df.schema["obs_value"] == pl.String:
        obs_value = obs_value.str.replace(r"[^0-9.\-eE]", "", literal=False)

    df = df.with_columns(
        obs_value.cast(pl.Float64, strict=False).alias("obs_value"),
        pl.col("unit_mult").cast(pl.Int64, strict=False),
    )

    # Parse the time period into a date, preserving frequency.
    df = df.with_columns(
        pl.col("time_period").alias("time_period_raw"),
    )

    return df
