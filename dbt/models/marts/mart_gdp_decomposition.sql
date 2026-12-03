-- Analysis-ready quarterly GDP expenditure components.
{{ config(materialized='table') }}

select
    quarter,
    year,
    quarter_num,
    component,
    value_mdt
from {{ ref('stg_gdp_decomposition') }}
