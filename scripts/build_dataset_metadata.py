"""Build dbt metadata seeds from the INS CSV headers.

Each INS CSV carries a `Unit : ...` and `Source : ...` preamble that the
ingestion drops. This script reads those, normalises them into
(unit, scale, measure_type), and writes:

    dbt/seeds/dataset_metadata.csv          one row per dataset
    dbt/seeds/category_unit_overrides.csv   categories whose unit differs

Run from the project root:  python scripts/build_dataset_metadata.py
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ins"
SEEDS = ROOT / "dbt" / "seeds"


def slug(name: str) -> str:
    name = name.lower()
    for src, dst in [
        ("é", "e"), ("è", "e"), ("ê", "e"), ("à", "a"), ("â", "a"),
        ("ù", "u"), ("û", "u"), ("î", "i"), ("ô", "o"), ("ç", "c"),
    ]:
        name = name.replace(src, dst)
    name = re.sub(r"[^a-z0-9]+", "_", name)
    return name.strip("_")


# Postgres truncates identifiers to 63 chars, so a few slugs differ.
ALIASES = {
    "evolution_de_l_indice_des_prix_a_la_consommation_familiale_selon_l_annee_de_base_ipc":
        "evolution_de_l_indice_des_prix_a_la_consommation_familiale_selo",
    "indice_mensuel_des_prix_a_la_consommation_familiale_ipc_2015_100":
        "indice_mensuel_des_prix_a_la_consommation_familiale_ipc_2015_10",
}

# Raw "Unit" string -> (unit, scale, measure_type)
UNIT_MAP = {
    "ton": ("tonnes", "units", "physical"),
    "hectar": ("hectares", "units", "area"),
    "number": ("count", "units", "count"),
    "percentage": ("percent", "units", "percentage"),
    "dinars / hour": ("TND/hour", "units", "monetary"),
    "days": ("days", "units", "duration"),
    "thousand beds": ("thousand beds", "thousands", "count"),
    "thousand individuals": ("thousand persons", "thousands", "count"),
    "million dinars": ("TND million", "millions", "monetary"),
    "millions de dinars": ("TND million", "millions", "monetary"),
    "million de dinars": ("TND million", "millions", "monetary"),
    "(1962=100)": ("index", "units", "index"),
    "(2015 = 100)": ("index", "units", "index"),
}

# Datasets whose header unit does not describe the observation values. Several
# INS headers say "Number" or "hectar" while the figures are in thousands.
DATASET_OVERRIDES = {
    "distribution_of_agricultural_land_by_type_of_use":
        ("thousand hectares", "thousands", "area"),
    "evolution_of_the_area_sown_to_cereals":
        ("thousand hectares", "thousands", "area"),
    "distribution_of_livestock_by_region": ("thousand head", "thousands", "count"),
    "livestock_number": ("thousand head", "thousands", "count"),
    "poultry_farming": ("thousand head", "thousands", "count"),
    "employed_by_industry": ("thousand persons", "thousands", "count"),
    "evolution_of_active_population_by_sex":
        ("thousand persons", "thousands", "count"),
    "job_creation_evolution_by_sex": ("thousand persons", "thousands", "count"),
    "inflation_glissement_annuel": ("percent", "units", "percentage"),
    "variations_des_indices_des_prix_a_la_consommation_ipc_2015_100":
        ("percent", "units", "percentage"),
}

# (dataset, category) -> (unit, scale, measure_type)
CATEGORY_OVERRIDES = {
    # The other rows of this table really are in tonnes.
    ("agricultural_product_harvested", "Total grain"):
        ("thousand tonnes", "thousands", "physical"),
    ("total_production_of_meat_by_type", "Eggs (million pieces)"):
        ("million pieces", "millions", "count"),
    ("structural_data_for_agriculture", "Number of farms"):
        ("farms", "units", "count"),
    ("general_data", "Average number of households per occupied housing"):
        ("households/housing", "units", "ratio"),
    ("general_data", "Average number of persons per occupied housing"):
        ("persons/housing", "units", "ratio"),
    ("general_data", "Number of units (in thousands)"):
        ("units", "thousands", "count"),
    ("general_data_1", "Average number of persons per household"):
        ("persons/household", "units", "ratio"),
    ("general_data_1", "Number of households (thousands)"):
        ("households", "thousands", "count"),
    ("general_data_1", "Share of households owning a car (%)"):
        ("percent", "units", "percentage"),
    ("general_data_1", "Share of households owning a fixed line (%)"):
        ("percent", "units", "percentage"),
    ("general_data_1", "Share of households owning a television set (%)"):
        ("percent", "units", "percentage"),
}


def read_meta(path: Path) -> tuple[str, str]:
    unit = source = ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[:12]:
        cell = line.split(";")[0].strip().strip('"').strip()
        low = cell.lower()
        if low.startswith("unit"):
            unit = cell.split(":", 1)[1].strip() if ":" in cell else ""
        elif low.startswith("source"):
            source = cell.split(":", 1)[1].strip() if ":" in cell else ""
    return unit, source


def normalise(unit: str) -> tuple[str, str, str]:
    key = re.sub(r"\s+", " ", unit.strip().lower())
    if key in UNIT_MAP:
        return UNIT_MAP[key]
    if "million" in key:
        return ("TND million", "millions", "monetary")
    if "thousand" in key:
        return ("thousand units", "thousands", "count")
    if "percent" in key or "%" in key:
        return ("percent", "units", "percentage")
    if "index" in key or "= 100" in key or "=100" in key:
        return ("index", "units", "index")
    if "dinar" in key:
        return ("TND", "units", "monetary")
    if "ton" in key:
        return ("tonnes", "units", "physical")
    if "hectar" in key:
        return ("hectares", "units", "area")
    if "day" in key:
        return ("days", "units", "duration")
    return ("unknown", "units", "other")


def main() -> None:
    rows = []
    for path in sorted(RAW.rglob("*.csv")):
        dataset = ALIASES.get(slug(path.stem), slug(path.stem))
        raw_unit, source = read_meta(path)
        if dataset in DATASET_OVERRIDES:
            unit, scale, measure = DATASET_OVERRIDES[dataset]
        else:
            unit, scale, measure = normalise(raw_unit)
        rows.append({
            "sector": path.parent.name,
            "dataset": dataset,
            "unit": unit,
            "scale": scale,
            "measure_type": measure,
            "source": source,
        })

    rows.append({
        "sector": "gdp",
        "dataset": "gdp_decomposition",
        "unit": "TND million",
        "scale": "millions",
        "measure_type": "monetary",
        "source": "INS",
    })
    rows.sort(key=lambda r: (r["sector"], r["dataset"]))

    overrides = [
        {
            "dataset": dataset,
            "category": category,
            "unit": unit,
            "scale": scale,
            "measure_type": measure,
        }
        for (dataset, category), (unit, scale, measure) in CATEGORY_OVERRIDES.items()
    ]
    overrides.sort(key=lambda r: (r["dataset"], r["category"]))

    SEEDS.mkdir(parents=True, exist_ok=True)
    with open(SEEDS / "dataset_metadata.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["sector", "dataset", "unit", "scale", "measure_type", "source"]
        )
        writer.writeheader()
        writer.writerows(rows)

    with open(SEEDS / "category_unit_overrides.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["dataset", "category", "unit", "scale", "measure_type"]
        )
        writer.writeheader()
        writer.writerows(overrides)

    print(f"wrote {len(rows)} datasets and {len(overrides)} category overrides")


if __name__ == "__main__":
    main()
