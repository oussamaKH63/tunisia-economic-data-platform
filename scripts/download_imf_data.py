"""Download the IMF monetary and fiscal XML files used by the pipeline."""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.download import save_if_valid
from ingestion.imf_sdmx import read_imf_sdmx

BASE = "https://api.imf.org/external/sdmx/2.1/data"

SOURCES = [
    (
        f"{BASE}/IMF.STA,MFS_MA,10.0.1/TUN?startPeriod=1990",
        PROJECT_ROOT / "data" / "raw" / "ins" / "monetary" / "MFS_MA.xml",
    ),
    (
        f"{BASE}/IMF.STA,MFS_IR,9.0.0/TUN?startPeriod=1990",
        PROJECT_ROOT / "data" / "raw" / "ins" / "monetary" / "MFS_IR.xml",
    ),
    (
        f"{BASE}/IMF.STA,MFS_CBS,24.0.0/TUN?startPeriod=1990",
        PROJECT_ROOT / "data" / "raw" / "ins" / "monetary" / "MFS_CBS.xml",
    ),
    (
        f"{BASE}/IMF.FAD,FM,5.0.0/TUN?startPeriod=1990",
        PROJECT_ROOT / "data" / "raw" / "ins" / "fiscal" / "FM.xml",
    ),
]


def main() -> None:
    for url, dest in SOURCES:
        print(f"Downloading {dest.name}...")
        with urllib.request.urlopen(url, timeout=90) as response:
            save_if_valid(response.read(), dest, read_imf_sdmx)
    print(f"Wrote {len(SOURCES)} files.")


if __name__ == "__main__":
    main()
