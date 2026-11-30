-- IMF unemployment series (UEM domain), annual.
select
    cast(time_period as int) as year,
    obs_value as unemployment_rate_pct,
    indicator
from {{ source('raw', 'uem') }}
where obs_value is not null
