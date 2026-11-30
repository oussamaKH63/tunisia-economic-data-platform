"""Data ingestion package for the Tunisia economic data platform."""

from ingestion.ins_csv import read_ins_csv
from ingestion.ins_xlsx import (
    read_gdp_decomposition,
    read_gdp_value_added,
    read_gdp_workbook,
)
from ingestion.imf_sdmx import read_imf_sdmx
from ingestion.registry import (
    CURATED_DIR,
    RAW_DIR,
    curated_output_dir,
    reader_for,
    sector_of,
)

__all__ = [
    "read_ins_csv",
    "read_gdp_decomposition",
    "read_gdp_value_added",
    "read_gdp_workbook",
    "read_imf_sdmx",
    "CURATED_DIR",
    "RAW_DIR",
    "curated_output_dir",
    "reader_for",
    "sector_of",
]
