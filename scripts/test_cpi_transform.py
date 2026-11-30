
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import polars as pl
from ingestion.ins_csv import read_ins_csv

file_path = (
    PROJECT_ROOT
    / "data/raw/ins/pci"
    / "Indice mensuel des prix à la consommation familiale - IPC (2015=100).csv"
)

df = read_ins_csv(file_path)

# Convert monthly columns into rows.
long_df = df.unpivot(
    index="category",
    variable_name="month",
    value_name="cpi_index",
)


# Convert French month names into proper dates.
month_mapping = {
    "janvier": 1,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
}

long_df = long_df.with_columns(
    pl.col("month")
    .map_elements(
        lambda value: f"{value.split()[1]}-{month_mapping[value.split()[0].lower()]:02d}-01",
        return_dtype=pl.String,
    )
    .str.to_date("%Y-%m-%d")
    .alias("month")
)

# Convert index values from strings to numbers.
long_df = long_df.with_columns(
    pl.col("cpi_index").cast(pl.Float64)
)

print("Shape:", long_df.shape)
print(long_df)

# Data quality checks
print("\n--- Data Quality Checks ---")

print("Total rows:", long_df.height)
print("Null values:", long_df.null_count())
print("Duplicate rows:", long_df.is_duplicated().sum())

print("\nDate range:")
print(long_df.select(
    pl.col("month").min().alias("first_month"),
    pl.col("month").max().alias("last_month"),
))

print("\nCategories:")
print(long_df.select("category").unique().sort("category"))