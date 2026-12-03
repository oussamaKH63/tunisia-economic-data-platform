"""Download the IMF monetary and fiscal XML files used by the pipeline."""

from __future__ import annotations

import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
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
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {dest.name}...")
        urllib.request.urlretrieve(url, dest)
    print(f"Wrote {len(SOURCES)} files.")


if __name__ == "__main__":
    main()
