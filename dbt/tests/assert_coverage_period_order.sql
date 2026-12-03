-- First period must not be after last period.
select *
from {{ ref('mart_dataset_coverage') }}
where first_period > last_period
