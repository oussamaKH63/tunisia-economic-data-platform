-- The four quarters must add up to the published annual value, per industry.
-- Catches mislabelled or missing quarters and mixed workbook releases.
with quarterly as (
    select industry, left(period, 4) as year, count(*) as quarters, sum(value_mdt) as total
    from {{ ref('stg_gdp_value_added') }}
    where is_quarter
    group by 1, 2
)

select a.industry, a.period, a.value_mdt, q.total, q.quarters
from {{ ref('stg_gdp_value_added') }} a
left join quarterly q
    on q.industry = a.industry
    and q.year = a.period
where not a.is_quarter
  and (
      q.quarters is distinct from 4
      or abs(q.total - a.value_mdt) > 0.001 * abs(a.value_mdt)
  )
