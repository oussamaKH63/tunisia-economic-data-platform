-- Tidy, analysis-ready long table across all INS sectors: one row per
-- (sector, dataset, category, period) with a real date and typed value.
{{ config(materialized='table') }}

select distinct
    sector,
    dataset,
    category,
    period_type,
    period_date,
    period_label,
    extract(year from period_date)::int as year,
    extract(quarter from period_date)::int as quarter,
    extract(month from period_date)::int as month,
    value
from {{ ref('stg_ins_wide_long') }}
