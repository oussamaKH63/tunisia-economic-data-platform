"""Registry mapping raw data files to readers and curated output paths.

Each entry describes one raw file:
    - reader: which ingestion function can parse it
    - output: curated parquet file name (under data/curated)
    - dataset: logical dataset name (used as a column where useful)

Files not covered here fall back to the generic CSV reader.
"""

from pathlib import Path

from ingestion.bct import read_bct_export
from ingestion.imf_sdmx import read_imf_sdmx
from ingestion.ins_csv import read_ins_csv
from ingestion.ins_xlsx import (
    read_gdp_decomposition,
    read_gdp_value_added,
)


RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "ins"
CURATED_DIR = Path(__file__).resolve().parents[1] / "data" / "curated"


class GDPValueAdded:
    reader = staticmethod(read_gdp_value_added)
    output = "gdp_value_added.parquet"
    dataset = "gdp_value_added"


class GDPDecomposition:
    reader = staticmethod(read_gdp_decomposition)
    output = "gdp_decomposition.parquet"
    dataset = "gdp_decomposition"


class IMFSdmx:
    reader = staticmethod(read_imf_sdmx)
    output = None  # one parquet per source file
    dataset = "imf_sdmx"

    @staticmethod
    def output_for(path: Path) -> str:
        return f"imf_{path.stem.lower()}.parquet"


class INSCsv:
    reader = staticmethod(read_ins_csv)
    output = None  # one parquet per source file
    dataset = "ins_csv"

    @staticmethod
    def output_for(path: Path) -> str:
        return f"{path.stem.lower()}.parquet"


class BCTExport:
    reader = staticmethod(read_bct_export)
    output = None  # one parquet per source file
    dataset = "bct"

    @staticmethod
    def output_for(path: Path) -> str:
        return f"{path.stem.lower()}.parquet"


def reader_for(path: Path) -> tuple:
    """Pick the right reader class for a raw file.

    Returns (reader_class, kwargs) or (None, None) if unsupported.
    """
    suffix = path.suffix.lower()

    if suffix == ".xml":
        return IMFSdmx, {}

    if suffix == ".html":
        return BCTExport, {}

    if suffix == ".xlsx":
        # GDP workbooks carry two sheets; both readers are applied
        # by the pipeline, so return the pair via GDP* classes.
        return GDPValueAdded, {"also": GDPDecomposition}

    if suffix == ".csv":
        return INSCsv, {}

    return None, None


def sector_of(path: Path) -> str:
    """Return the sector folder name (parent of the file)."""
    return path.parent.name


def curated_output_dir(sector: str) -> Path:
    return CURATED_DIR / sector
