"""Download BCT monetary and exchange-rate tables as HTML exports.

The BCT statistics site exposes each series through a page that posts to
`stat_mens_csv.jsp`. Despite the name, the endpoint returns an HTML table with
dates on the left and the selected columns on the right; `ingestion/bct.py`
parses that layout.

Usage:
    python scripts/download_bct_data.py
"""

from __future__ import annotations

import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.bct import read_bct_export
from ingestion.download import save_if_valid

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "ins" / "bct"
PAGE = "https://www.bct.gov.tn/bct/siteprod/tableau_statistique_a.jsp?params="
EXPORT = "https://www.bct.gov.tn/bct/siteprod/stat_mens_csv.jsp"

HEADERS = {"User-Agent": "Mozilla/5.0"}

SERIES = [
    {
        "name": "bct_policy_rate",
        "pilote": "PL203260",
        "variables": [f"V203260{index:03d}" for index in range(1, 13)],
        "start": "19871231",
        "fallback_end": "20261231",
    },
    {
        "name": "bct_money_market_rate",
        "pilote": "PL203105",
        "variables": [f"V203105{index:03d}" for index in range(1, 13)],
        "start": "19871231",
        "fallback_end": "20261231",
    },
    {
        "name": "bct_exchange_rates",
        "pilote": "PL203130",
        "variables": [f"V203130{index:03d}" for index in range(1, 5)],
        "start": "20040102",
        "fallback_end": "20261231",
    },
    {
        "name": "bct_monetary_aggregates",
        "pilote": "PL203276",
        "variables": [f"V203276{index:03d}" for index in range(1, 37)],
        "start": "20011231",
        "fallback_end": "20261031",
    },
]


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def _latest_date(pilote: str, fallback: str) -> str:
    raw = _get(PAGE + pilote).decode("utf-8", errors="replace")
    dates = re.findall(r'<option value="((?:19|20)\d{6})">', raw)
    return max(dates) if dates else fallback


def _export_url(pilote: str, variables: list[str], start: str, end: str) -> str:
    categories = "'0'," + ",".join(f"'{variable}'" for variable in variables)
    encoded = urllib.parse.quote(categories, safe="")
    return (
        f"{EXPORT}?pilote={pilote}&cat={encoded}"
        f"&db={start}&df={end}&la="
    )


def main() -> None:
    for series in SERIES:
        end = _latest_date(series["pilote"], series["fallback_end"])
        url = _export_url(
            series["pilote"], series["variables"], series["start"], end
        )
        data = _get(url)
        destination = RAW_DIR / f"{series['name']}.html"
        rows = save_if_valid(data, destination, read_bct_export)
        print(
            f"Wrote {destination.name} "
            f"({rows:,} rows, {series['start']}..{end})"
        )


if __name__ == "__main__":
    main()
