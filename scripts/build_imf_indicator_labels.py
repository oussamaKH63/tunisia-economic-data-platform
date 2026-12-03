"""Build dbt/seeds/imf_indicator_labels.csv from IMF SDMX codelists.

Reads the indicator codes actually present in the raw IMF files and resolves
their human-readable names from the data structure definitions, caching the
latter under data/raw/imf_dsd/.
"""

from __future__ import annotations

import csv
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "ins"
CACHE_DIR = PROJECT_ROOT / "data" / "raw" / "imf_dsd"
OUT_FILE = PROJECT_ROOT / "dbt" / "seeds" / "imf_indicator_labels.csv"

FLOWS = [
    (
        "mfs_ma",
        RAW_DIR / "monetary" / "MFS_MA.xml",
        "https://api.imf.org/external/sdmx/2.1/datastructure/IMF.STA/DSD_MFS_MA/10.0.0?references=all",
        "CL_MFS_MA_INDICATOR",
    ),
    (
        "mfs_ir",
        RAW_DIR / "monetary" / "MFS_IR.xml",
        "https://api.imf.org/external/sdmx/2.1/datastructure/IMF.STA/DSD_MFS_IR/9.0.0?references=all",
        "CL_MFS_IR_INDICATOR",
    ),
    (
        "mfs_cbs",
        RAW_DIR / "monetary" / "MFS_CBS.xml",
        "https://api.imf.org/external/sdmx/2.1/datastructure/IMF.STA/DSD_MFS_CBS/26.0.0?references=all",
        "CL_MFS_CBS_INDICATOR",
    ),
    (
        "fm",
        RAW_DIR / "fiscal" / "FM.xml",
        "https://api.imf.org/external/sdmx/2.1/datastructure/IMF.FAD/DSD_FM/8.0.0?references=all",
        "CL_FM_INDICATOR",
    ),
]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _ensure_dsd(dataset: str, url: str) -> Path:
    dest = CACHE_DIR / f"{dataset}.xml"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {dataset} DSD...")
        urllib.request.urlretrieve(url, dest)
    return dest


def _codelist(path: Path, codelist_id: str) -> dict[str, str]:
    root = ET.parse(path).getroot()
    labels: dict[str, str] = {}
    for codelist in root.iter():
        if _local(codelist.tag) != "Codelist" or codelist.get("id") != codelist_id:
            continue
        for code in codelist:
            if _local(code.tag) != "Code":
                continue
            name = ""
            for child in code:
                if _local(child.tag) == "Name":
                    name = (child.text or "").strip()
                    break
            labels[code.get("id", "")] = name
    return labels


def _indicators(path: Path) -> set[str]:
    root = ET.parse(path).getroot()
    codes: set[str] = set()
    for series in root.iter():
        if _local(series.tag) == "Series":
            code = series.get("INDICATOR")
            if code:
                codes.add(code)
    return codes


def main() -> None:
    rows: list[tuple[str, str, str]] = []
    for dataset, raw_path, url, codelist_id in FLOWS:
        labels = _codelist(_ensure_dsd(dataset, url), codelist_id)
        for code in sorted(_indicators(raw_path)):
            rows.append((dataset, code, labels.get(code, "")))

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["dataset", "indicator", "indicator_name"])
        writer.writerows(rows)
    print(f"Wrote {len(rows)} indicator labels to {OUT_FILE}")


if __name__ == "__main__":
    main()
