"""Reader for the Banque Centrale de Tunisie (BCT) HTML table exports.

The BCT statistics site serves each series through `stat_mens_csv.jsp`, which
(despite its name) returns two side-by-side HTML tables: dates on the left and
the selected columns on the right. Depending on the series the right-hand
columns are either months (monthly rates) or individual indicators (monetary
aggregates, exchange rates).
"""

from __future__ import annotations

import html
import re
from datetime import date, datetime
from pathlib import Path

import polars as pl

MONTHS = {
    "janvier": 1,
    "fevrier": 2,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
    "décembre": 12,
}

DATASETS = {
    "bct_policy_rate": {
        "series": "Taux d'intérêt directeur",
        "frequency": "monthly",
        "unit": "%",
        "scale": "units",
        "measure_type": "percentage",
        "zero_is_null": True,
    },
    "bct_money_market_rate": {
        "series": "Taux moyen du marché monétaire (TMM)",
        "frequency": "monthly",
        "unit": "%",
        "scale": "units",
        "measure_type": "percentage",
        "zero_is_null": True,
    },
    "bct_exchange_rates": {
        "series": None,
        "frequency": "daily",
        "unit": "TND",
        "scale": "units",
        "measure_type": "ratio",
        "zero_is_null": True,
    },
    "bct_monetary_aggregates": {
        "series": None,
        "frequency": "monthly",
        "unit": "TND",
        "scale": "millions",
        "measure_type": "monetary",
        "zero_is_null": False,
    },
}

SCHEMA = {
    "dataset": pl.String,
    "series": pl.String,
    "period_date": pl.Date,
    "period": pl.String,
    "year": pl.Int64,
    "month": pl.Int64,
    "value": pl.Float64,
    "frequency": pl.String,
    "unit": pl.String,
    "scale": pl.String,
    "measure_type": pl.String,
    "source": pl.String,
}

_MISSING = {"", "-", "--", "...", "n.d.", "nd", "N.D."}


def _clean(text: str) -> str:
    text = html.unescape(text)
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _text(fragment: str) -> str:
    return _clean(re.sub(r"<[^>]+>", " ", fragment))


def _number(value: str) -> float | None:
    value = _clean(value)
    if value in _MISSING:
        return None
    value = value.replace(" ", "").replace("%", "")
    if "," in value and "." in value:
        value = value.replace(".", "").replace(",", ".")
    else:
        value = value.replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%d/%m/%Y").date()


def _read_html(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _is_month_columns(labels: list[str]) -> bool:
    hits = sum(1 for label in labels if _clean(label).lower() in MONTHS)
    return hits >= max(2, len(labels) // 2)


def read_bct_export(path: str | Path) -> pl.DataFrame:
    """Parse a BCT HTML export into a tidy long DataFrame."""
    path = Path(path)
    meta = DATASETS.get(path.stem)
    if meta is None:
        raise ValueError(f"Unknown BCT dataset: {path.stem}")

    raw = _read_html(path)
    theads = re.findall(r"<thead[^>]*>(.*?)</thead>", raw, re.S | re.I)
    if len(theads) < 2:
        raise ValueError(f"Unexpected BCT export layout in {path}")

    dates = re.findall(r"\b(\d{2}/\d{2}/\d{4})\b", theads[0])
    labels = [
        _text(cell)
        for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", theads[1], re.S)
    ]
    labels = [label for label in labels if label]
    if not dates or not labels:
        raise ValueError(f"No dates or indicators in {path}")

    body = re.search(
        r'<tbody[^>]*class="bct-mod-content-1"[^>]*>(.*?)</tbody>',
        raw,
        re.S | re.I,
    )
    if body is None:
        raise ValueError(f"No value table in {path}")

    value_rows = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body.group(1), re.S):
        value_rows.append(
            [
                _text(cell)
                for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
            ]
        )

    # The export adds a trailing empty row; keep one row per date.
    value_rows = value_rows[: len(dates)]
    while len(value_rows) < len(dates):
        value_rows.append([])

    month_columns = _is_month_columns(labels)
    rows = []

    for date_text, cells in zip(dates, value_rows):
        period = _parse_date(date_text)

        if month_columns:
            for index, label in enumerate(labels):
                month = MONTHS[_clean(label).lower()]
                value = _number(cells[index]) if index < len(cells) else None
                if value is None or (meta["zero_is_null"] and value == 0):
                    continue
                rows.append(
                    {
                        "dataset": path.stem,
                        "series": meta["series"],
                        "period_date": date(period.year, month, 1),
                        "period": f"{period.year:04d}-{month:02d}",
                        "year": period.year,
                        "month": month,
                        "value": value,
                        "frequency": meta["frequency"],
                        "unit": meta["unit"],
                        "scale": meta["scale"],
                        "measure_type": meta["measure_type"],
                        "source": "BCT",
                    }
                )
        else:
            if meta["frequency"] == "monthly":
                period_date = date(period.year, period.month, 1)
                period_label = f"{period.year:04d}-{period.month:02d}"
            else:
                period_date = period
                period_label = period.isoformat()

            for index, label in enumerate(labels):
                value = _number(cells[index]) if index < len(cells) else None
                if value is None or (meta["zero_is_null"] and value == 0):
                    continue
                rows.append(
                    {
                        "dataset": path.stem,
                        "series": label,
                        "period_date": period_date,
                        "period": period_label,
                        "year": period.year,
                        "month": period.month,
                        "value": value,
                        "frequency": meta["frequency"],
                        "unit": meta["unit"],
                        "scale": meta["scale"],
                        "measure_type": meta["measure_type"],
                        "source": "BCT",
                    }
                )

    if not rows:
        raise ValueError(f"No observations found in {path}")

    return pl.DataFrame(rows, schema=SCHEMA)
