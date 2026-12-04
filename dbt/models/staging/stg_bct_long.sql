-- Union the BCT HTML table exports into one long table.
{{ config(materialized='view') }}

{% set datasets = [
    'bct_policy_rate',
    'bct_money_market_rate',
    'bct_exchange_rates',
    'bct_monetary_aggregates',
] %}
{% for dataset in datasets %}
select
    dataset,
    series,
    period_date,
    period,
    year,
    month,
    value,
    frequency,
    unit,
    scale,
    measure_type,
    source
from {{ source('raw', dataset) }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
