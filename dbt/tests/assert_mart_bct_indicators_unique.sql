-- Each BCT series must be unique per period.
select
    dataset,
    series,
    period_date,
    count(*) as row_count
from {{ ref('mart_bct_indicators') }}
group by dataset, series, period_date
having count(*) > 1
