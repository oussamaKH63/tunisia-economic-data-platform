-- Each monetary series must be unique per period and measurement basis.
select
    dataset,
    indicator,
    frequency,
    unit_code,
    scale_code,
    type_of_transformation,
    time_period,
    count(*) as row_count
from {{ ref('mart_imf_monetary') }}
group by
    dataset,
    indicator,
    frequency,
    unit_code,
    scale_code,
    type_of_transformation,
    time_period
having count(*) > 1
