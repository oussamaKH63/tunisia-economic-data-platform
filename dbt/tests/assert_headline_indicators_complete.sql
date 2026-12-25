-- Every headline indicator must be present exactly once. A renamed source
-- label would otherwise drop a figure from the dashboard without an error.
select expected.sort_order, count(h.indicator) as row_count
from generate_series(1, 9) as expected(sort_order)
left join {{ ref('mart_headline_indicators') }} h
    on h.sort_order = expected.sort_order
group by 1
having count(h.indicator) <> 1
