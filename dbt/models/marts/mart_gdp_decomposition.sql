-- Analysis-ready quarterly GDP expenditure components.
{{ config(materialized='table') }}

select
    g.quarter,
    g.year,
    g.quarter_num,
    g.component,
    g.value_mdt,
    m.unit,
    m.scale,
    m.measure_type,
    m.source
from {{ ref('stg_gdp_decomposition') }} g
left join {{ ref('dataset_metadata') }} m
    on m.dataset = 'gdp_decomposition'
