-- Tidy, analysis-ready long table across all INS sectors: one row per
-- (sector, dataset, category, period) with a real date and typed value,
-- plus unit/scale/measure metadata from the source headers.
{{ config(materialized='table') }}

with base as (
    select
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
),

meta as (
    select
        b.*,
        coalesce(o.unit, m.unit) as unit,
        coalesce(o.scale, m.scale) as scale,
        coalesce(o.measure_type, m.measure_type) as measure_type,
        m.source
    from base b
    left join {{ ref('dataset_metadata') }} m
        on m.dataset = b.dataset
    left join {{ ref('category_unit_overrides') }} o
        on o.dataset = b.dataset
        and o.category = b.category
)

select distinct *
from meta
