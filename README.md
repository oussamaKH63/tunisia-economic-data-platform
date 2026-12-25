# Tunisia Economic Data Platform

An end-to-end data engineering project that ingests Tunisia's official economic
indicators (INS) and international trade/finance series (IMF SDMX), models them
with dbt, and exposes them for analysis in Metabase.

## Architecture

```
data/raw/ins/**            (CSV, XLSX)
data/raw/ins/**            (IMF SDMX XML: trade, labor, monetary, fiscal)
data/raw/ins/bct/**        (BCT HTML table exports)
        │
        ▼
ingestion/  (Polars readers → normalised, long-format data)
        │
        ▼
data/curated/**/*.parquet  (one file per dataset, not committed)
        │
        ▼
ingestion/db.py            (loads parquet into Postgres `raw` schema)
        │
        ▼
dbt staging (views) → dbt marts (tables)
        │
        ▼
Metabase dashboards
```

## Tech stack

- **Ingestion:** Python 3.12, Polars
- **Warehouse:** PostgreSQL 16 (Docker)
- **Transformation:** dbt (`dbt-postgres`)
- **BI:** Metabase (Docker)

## Project layout

```
ingestion/
  ins_csv.py      INS CSV reader (skips metadata, finds the header)
  ins_xlsx.py     GDP quarterly Excel workbooks (value added + decomposition)
  imf_sdmx.py     IMF SDMX 2.1 XML reader (BOP6, EMP, UEM, ...)
  bct.py          BCT HTML table reader (policy rate, FX, monetary aggregates)
  registry.py     file → reader mapping
  pipeline.py     raw → data/curated/*.parquet
  db.py           data/curated/*.parquet → Postgres `raw` schema
dbt/
  models/staging/ staging views (one per source)
  models/marts/   analytics tables
  seeds/          dataset, category and IMF indicator metadata
scripts/          metadata generators (INS units, IMF indicator labels)
docker-compose.yml  Postgres + Metabase
requirements.txt
```

## Prerequisites

- Python 3.12
- Docker Desktop (for Postgres + Metabase)

## Setup

```powershell
# 1. Python environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Start Postgres (and optionally Metabase)
docker compose up -d postgres
# docker compose up -d metabase

# 3. Configure credentials
copy .env.example .env
copy dbt\profiles.example.yml dbt\profiles.yml
```

`.env` keys (all optional; defaults match `docker-compose.yml`):

```
POSTGRES_HOST=localhost
POSTGRES_PORT=5434
POSTGRES_DB=tunisia_economy
POSTGRES_USER=tunisia
POSTGRES_PASSWORD=tunisia_dev
```

## Running the pipeline

One command downloads the BCT and IMF data, ingests, loads Postgres and runs
`dbt build`. INS files are still downloaded by hand into `data/raw/ins/`.

```powershell
python scripts/refresh.py
python scripts/refresh.py --skip-download    # rebuild from the files on disk
```

A download that does not parse, or that shrinks by more than 10%, is rejected
and the current file is kept.

To run the steps one by one:

```powershell
# 1. Raw files → curated parquet
python -m ingestion.pipeline                 # everything
python -m ingestion.pipeline --sector gdp    # one sector
python -m ingestion.pipeline --dry-run       # preview

# 2. Curated parquet → Postgres `raw` schema
python -m ingestion.db
python -m ingestion.db --sector gdp --drop   # drop & recreate `raw`

# 3. Load seeds, build models and run tests
dbt build --project-dir dbt --profiles-dir dbt
```

### Viewing the data

```powershell
# dbt docs + lineage graph  → http://localhost:8080
dbt docs generate --project-dir dbt --profiles-dir dbt
dbt docs serve    --project-dir dbt --profiles-dir dbt --port 8080

# Metabase  → http://localhost:3300
docker compose up -d metabase
```

## Tests

The test suite uses the standard-library `unittest` runner (no extra deps):

```powershell
python -m unittest discover -s tests -t . -v
```

`pytest` also collects these tests if you prefer it
(`pip install -r requirements-dev.txt`, then `pytest`).

## Data model

**Staging (views, `analytics_staging`):**

| Model | Source | Grain |
| --- | --- | --- |
| `stg_gdp_value_added` | INS GDP workbooks | industry × period (quarter/year) |
| `stg_employment` | IMF EMP | year |
| `stg_unemployment` | IMF UEM | year |
| `stg_inflation` | INS CPI (glissement annuel) | month, all-items |
| `stg_trade_balance` | INS trade balance | year |
| `stg_ins_wide_long` | All wide INS tables (9 sectors, 49 datasets) | sector × dataset × category × period |
| `stg_gdp_decomposition` | INS GDP decomposition | component × quarter |
| `stg_imf_long` | IMF SDMX (BOP6, CGD, EXD, IIP6, MET) | dataset × indicator × unit × period |
| `stg_imf_mfs_long` | IMF SDMX monetary (MFS_MA, MFS_IR, MFS_CBS) | dataset × indicator × frequency × period |
| `stg_imf_fiscal_long` | IMF Fiscal Monitor (FM) | indicator × year |
| `stg_bct_long` | BCT HTML exports (policy rate, TMM, FX, monetary aggregates) | dataset × series × period |

`stg_ins_wide_long` unpivots every wide INS table (a `category` column plus one
column per period) into long format and parses the mixed period labels:
annual (`2020`), quarterly (`T1-2020`, `first-quarter 2024`) and monthly
(`juin 2026`, `June 2025`, `février 2026`).

Both marts carry `unit`, `scale` (`units`/`thousands`/`millions`/`billions`),
`measure_type` and `source`. INS metadata is generated from the source
`Unit :`/`Source :` headers into the `dataset_metadata` seed;
`category_unit_overrides` fixes categories whose unit differs from their
dataset default (e.g. eggs in million pieces vs meat in tonnes).

`mart_dataset_coverage` is the monitoring layer: for each dataset it records
row counts, period range, units and `is_stale`, which compares the last period
with a frequency-aware threshold (1 month daily, 6 monthly, 12 quarterly, 24 annual).

**Marts (tables, `analytics_marts`):**

| Model | Description |
| --- | --- |
| `mart_macro_overview` | Annual GDP, unemployment, employment, exports/imports, trade balance |
| `mart_headline_indicators` | One row per headline indicator: latest value, previous value and value a year earlier |
| `mart_sector_indicators` | Tidy long series for all sectors, with `year`/`quarter`/`month` and typed `value` |
| `mart_imf_series` | Tidy IMF series (BOP6, CGD, EXD, IIP6, MET) with dates and `period_type` |
| `mart_imf_monetary` | Tidy IMF monetary series (broad money, money market rate, central bank survey) |
| `mart_imf_fiscal` | Annual IMF Fiscal Monitor ratios for Tunisia (% of GDP) |
| `mart_bct_indicators` | Tidy BCT policy rate, TMM, exchange rates and monetary aggregates |
| `mart_gdp_decomposition` | Quarterly GDP expenditure components (INS) |
| `mart_dataset_coverage` | Per-dataset row counts, period range, units and a frequency-aware stale flag |

## Notes & limitations

- The `data/` directory is **not committed**; regenerate it with the ingestion
  pipeline.
- `dbt/profiles.yml` and `.env` contain credentials and are gitignored.
- GDP source workbooks currently cover 2020 onward, so `gdp_mdt` in the mart is
  null before 2020 even though employment/trade series reach further back.
- The GDP Excel sheet stacks value-added levels, annual growth, and quarterly
  growth blocks under identical industry names; the reader keeps only the
  levels block.
- Every GDP workbook labels its 2023-Q3 column `T3-2022`; the reader repairs
  the label from its position and raises on any repeat it cannot resolve. When
  releases overlap, the newest one (`Tn_YYYY` in the file name) wins.
- Some INS headers understate the unit (e.g. "Number" for thousands of
  persons). `scripts/build_dataset_metadata.py` overrides those datasets.
- `distribution_of_livestock_by_region` packs species and region rows into the
  single `category` column, so region labels repeat across species;
  `mart_sector_indicators` deduplicates the identical rows, but that
  species/region context is not preserved.
- IMF SDMX series keep their raw indicator codes (e.g. `TMG_CIF_XDC`) and
  `unit_mult` scaling; `met` monthly trade is published at `unit_mult = 9`.
  Blank indicator codes in `cgd` are labelled `TOTAL`.
- The IMF `met` source mislabels a few recent months (reported in millions while
  the series says billions); `mart_imf_series` divides those by 1000 and a dbt
  test guards against outliers.
- Monetary coverage comes from IMF MFS (`mfs_ma`, `mfs_ir`, `mfs_cbs`), BCT
  and the IMF Fiscal Monitor (`fm`). The IMF money-market rate ends in
  2018-04, but the BCT TMM series now covers the current month; the Fiscal
  Monitor includes projections through 2031. They are not flagged in the file,
  so `fiscal_last_actual_year` in `dbt/dbt_project.yml` marks where actuals end;
  update it after refreshing the Fiscal Monitor.
- MFS levels arrive in base TND/USD units while `SCALE` states the
  presentation multiplier; `mart_imf_monetary` divides levels by `10^SCALE`
  and leaves percentage series unchanged.
- Refresh the IMF monetary/fiscal XML with
  `python scripts/download_imf_data.py`. `imf_indicator_labels` resolves IMF
  indicator codes to names; regenerate it with
  `python scripts/build_imf_indicator_labels.py`.
- BCT current indicators come from the BCT statistics site (`PL203260` policy
  rate, `PL203105` TMM, `PL203130` daily exchange rates, `PL203276` monetary
  aggregates and central-bank balance sheet). Refresh them with
  `python scripts/download_bct_data.py`; the HTML exports are parsed by
  `ingestion/bct.py`. Monetary levels are in millions of TND, rates in percent,
  and exchange rates in TND per quoted unit (JPY per 1000, MAD per 10). Zero
  placeholders in the rate/FX series are dropped and monthly periods are
  stored on the first of the month.
- Unit metadata is taken from the INS CSV preambles; regenerate the seeds with
  `python scripts/build_dataset_metadata.py` if the raw files change.

### Data-quality coverage report

Measures how complete each curated dataset actually is (populated cells vs
`--` placeholders) and flags stale series:

```powershell
python -m ingestion.coverage                     # report to console + docs/coverage_report.json
python -m ingestion.coverage --min-coverage 95    # exit 1 if any dataset is below 95%
```

Flags: `LOW-COVERAGE` (mean < 50%), `PARTIAL` (mean < 80%), `STALE` (no data
in the last 3+ years). The per-category detail (coverage %, first/latest
populated period) is in `docs/coverage_report.json`.
