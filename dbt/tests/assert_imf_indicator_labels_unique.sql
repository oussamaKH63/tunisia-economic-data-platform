-- Each IMF indicator must have exactly one label per dataset.
select dataset, indicator, count(*) as row_count
from {{ ref('imf_indicator_labels') }}
group by dataset, indicator
having count(*) > 1
