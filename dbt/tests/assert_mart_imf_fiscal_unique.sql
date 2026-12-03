-- Each fiscal indicator must be unique per period.
select dataset, indicator, period_date, count(*) as row_count
from {{ ref('mart_imf_fiscal') }}
group by dataset, indicator, period_date
having count(*) > 1
