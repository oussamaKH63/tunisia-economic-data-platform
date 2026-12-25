-- INS and IMF employment must agree to within 20% once scaled to persons.
-- Catches unit metadata that is wrong by a factor of 1000.
with ins as (
    select
        year,
        avg(value * case scale when 'thousands' then 1000 else 1 end) as persons
    from {{ ref('mart_sector_indicators') }}
    where dataset = 'employed_by_industry'
      and category = 'Distribution of employed population by industry'
    group by 1
)

select ins.year, ins.persons, imf.employed_persons
from ins
join {{ ref('stg_employment') }} imf on imf.year = ins.year
where abs(ins.persons / imf.employed_persons - 1) > 0.2
