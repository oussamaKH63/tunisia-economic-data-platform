-- Quarterly GDP expenditure decomposition (INS), already long in the source.
{{ config(materialized='view') }}

select
    quarter,
    component,
    value_mdt,
    source_file,
    extract(year from quarter)::int as year,
    extract(quarter from quarter)::int as quarter_num
from {{ source('raw', 'gdp_decomposition') }}
