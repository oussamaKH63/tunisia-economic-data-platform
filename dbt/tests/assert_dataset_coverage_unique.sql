-- Each dataset must appear exactly once in the coverage mart.
select mart, dataset, count(*) as row_count
from {{ ref('mart_dataset_coverage') }}
group by mart, dataset
having count(*) > 1
