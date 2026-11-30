-- IMF employment series (EMP domain), annual.
select
    cast(time_period as int) as year,
    obs_value * power(10, unit_mult) as employed_persons,
    indicator
from {{ source('raw', 'emp') }}
where obs_value is not null
