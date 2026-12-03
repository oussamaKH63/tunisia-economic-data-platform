-- Union the five IMF SDMX datasets into one long table. Each source has the
-- same shape: one observation per (indicator, counterpart, unit, period).
{{ config(materialized='view') }}

{% set datasets = ['bop6', 'cgd', 'exd', 'iip6', 'met'] %}
{% set ns = namespace(first=true) %}
{% for dataset in datasets %}
{% if not ns.first %}union all{% endif %}
{% set ns.first = false %}
select
    '{{ dataset }}' as dataset,
    data_domain,
    "REF_AREA" as ref_area,
    coalesce(nullif(trim(indicator), ''), 'TOTAL') as indicator,
    counterpart_area,
    freq,
    unit_mult,
    time_period,
    time_period_raw,
    obs_value
from {{ source('raw', dataset) }}
{% endfor %}
