-- Tidy BCT series: policy rate, money-market rate, exchange rates and the
-- monetary aggregates / central-bank balance sheet.
{{ config(materialized='table') }}

select
    dataset,
    case
        when dataset = 'bct_exchange_rates' then 'external'
        else 'monetary'
    end as sector,
    series,
    frequency,
    frequency as period_type,
    period_date,
    period,
    year,
    month,
    value,
    unit,
    scale,
    measure_type,
    source
from {{ ref('stg_bct_long') }}
where value is not null
