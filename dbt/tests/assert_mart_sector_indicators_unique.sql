-- Fails if the same (sector, dataset, category, period) appears more than
-- once. Source tables with repeated labels (e.g. livestock by region) are
-- deduplicated in mart_sector_indicators.
select
    sector,
    dataset,
    category,
    period_type,
    period_date,
    count(*) as row_count
from {{ ref('mart_sector_indicators') }}
group by 1, 2, 3, 4, 5
having count(*) > 1
