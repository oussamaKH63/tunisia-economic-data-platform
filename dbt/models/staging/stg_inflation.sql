-- Monthly inflation (glissement annuel) for the all-items index ('Ensemble').
-- The raw table is wide: one row per category, one column per 'Month YYYY'.
-- Unpivot dynamically so new months flow through without editing this model.
with unpivoted as (
    select
        category,
        month_label,
        raw_value
    from {{ source('raw', 'inflation_glissement_annuel') }} as src,
    lateral jsonb_each_text(to_jsonb(src) - 'category') as x(month_label, raw_value)
),

parsed as (
    select
        category,
        raw_value,
        case lower(split_part(trim(month_label), ' ', 1))
            when 'janvier' then 1
            when 'février' then 2
            when 'fevrier' then 2
            when 'mars' then 3
            when 'avril' then 4
            when 'mai' then 5
            when 'juin' then 6
            when 'juillet' then 7
            when 'août' then 8
            when 'aout' then 8
            when 'septembre' then 9
            when 'octobre' then 10
            when 'novembre' then 11
            when 'décembre' then 12
            when 'decembre' then 12
        end as month_num,
        cast((regexp_match(trim(month_label), '[0-9]{4}'))[1] as int) as year_num
    from unpivoted
)

select
    make_date(year_num, month_num, 1) as observation_date,
    cast(raw_value as double precision) as inflation_rate_pct,
    category
from parsed
where category = 'Ensemble'
  and month_num is not null
  and year_num is not null
  and raw_value is not null
  and trim(raw_value) not in ('--', '-', '')
order by observation_date
