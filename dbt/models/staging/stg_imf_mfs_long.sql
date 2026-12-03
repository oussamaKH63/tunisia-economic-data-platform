-- Union the IMF monetary datasets (monetary aggregates, interest rates and
-- central bank survey) into one long table.
{{ config(materialized='view') }}

{% set datasets = ['mfs_ma', 'mfs_ir', 'mfs_cbs'] %}
{% set ns = namespace(first=true) %}
{% for dataset in datasets %}
{% if not ns.first %}union all{% endif %}
{% set ns.first = false %}
select
    '{{ dataset }}' as dataset,
    country,
    indicator,
    {% if dataset == 'mfs_ma' %}unit{% else %}null::text{% endif %} as unit,
    frequency,
    scale,
    {% if dataset == 'mfs_cbs' %}type_of_transformation{% else %}null::text{% endif %} as type_of_transformation,
    time_period,
    time_period_raw,
    obs_value
from {{ source('raw', dataset) }}
{% endfor %}
