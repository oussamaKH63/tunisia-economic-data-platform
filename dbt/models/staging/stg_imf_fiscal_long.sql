-- Annual IMF Fiscal Monitor series for Tunisia, one row per indicator/period.
{{ config(materialized='view') }}

select
    'fm' as dataset,
    country,
    indicator,
    methodology,
    frequency,
    scale,
    time_period,
    time_period_raw,
    obs_value
from {{ source('raw', 'fm') }}
