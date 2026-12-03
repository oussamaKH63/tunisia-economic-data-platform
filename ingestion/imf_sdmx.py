"""Reader for IMF SDMX 2.1 structure-specific data files (the *.xml files).

These files share one layout:

    <message:StructureSpecificData>
      <message:Header>...</message:Header>
      <message:DataSet>
        <Series DATA_DOMAIN="..." REF_AREA="TN" INDICATOR="..."
                 COUNTERPART_AREA="..." FREQ="..." UNIT_MULT="..."/>
          <Obs TIME_PERIOD="2011" OBS_VALUE="3140"/>
          ...
      </message:DataSet>
    </message:StructureSpecificData>

Each Series carries the dimension attributes; each Obs is one observation of
that series. Different dataflows use different attribute sets (for example
COUNTRY/FREQUENCY/SCALE instead of REF_AREA/FREQ/UNIT_MULT), so every
attribute is kept and its name normalised to snake_case.
"""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import polars as pl


def _snake(name: str) -> str:
    return re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_imf_sdmx(file_path: str | Path) -> pl.DataFrame:
    """Parse an IMF SDMX 2.1 structure-specific XML file.

    Returns a long DataFrame with one row per observation:
        - every Series attribute becomes a column (snake_case)
        - plus 'time_period', 'obs_value' and 'time_period_raw'.
    """
    file_path = Path(file_path)
    root = ET.parse(file_path).getroot()

    rows = []

    for series in root.iter():
        if _local(series.tag) != "Series":
            continue
        attrs = {_snake(k): v for k, v in series.attrib.items()}
        for obs in series:
            if _local(obs.tag) != "Obs":
                continue
            row = dict(attrs)
            row.update({_snake(k): v for k, v in obs.attrib.items()})
            rows.append(row)

    if not rows:
        raise ValueError(f"No Series/Obs elements found in {file_path}")

    df = pl.DataFrame(rows, infer_schema_length=None)
    df = df.rename({col: _snake(col) for col in df.columns})

    if "obs_value" in df.columns:
        obs_value = pl.col("obs_value")
        if df.schema["obs_value"] == pl.String:
            obs_value = obs_value.str.replace(r"[^0-9.\-eE]", "", literal=False)
        df = df.with_columns(obs_value.cast(pl.Float64, strict=False).alias("obs_value"))

    if "unit_mult" in df.columns:
        df = df.with_columns(pl.col("unit_mult").cast(pl.Int64, strict=False))

    return df.with_columns(pl.col("time_period").alias("time_period_raw"))
