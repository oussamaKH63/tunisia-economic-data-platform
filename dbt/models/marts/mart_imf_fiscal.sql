-- Tidy IMF Fiscal Monitor series for Tunisia. The published indicators are
-- ratios to GDP, so every measure is a percentage.
{{ config(materialized='table') }}

with base as (
    select
        dataset,
        country,
        indicator,
        methodology,
        frequency,
        scale,
        time_period,
        obs_value,
        make_date(time_period::int, 1, 1) as period_date,
        'annual' as period_type,
        obs_value as value
    from {{ ref('stg_imf_fiscal_long') }}
    where time_period is not null
)

select
    base.dataset,
    base.country,
    base.indicator,
    labels.indicator_name,
    base.methodology,
    base.frequency,
    base.period_date,
    base.period_type,
    extract(year from base.period_date)::int as year,
    base.value,
    '%' as unit,
    'units' as scale,
    'percentage' as measure_type,
    'IMF SDMX (Fiscal Monitor)' as source
from base
left join {{ ref('imf_indicator_labels') }} as labels
    on labels.dataset = base.dataset
   and labels.indicator = base.indicator
where base.period_date is not null
