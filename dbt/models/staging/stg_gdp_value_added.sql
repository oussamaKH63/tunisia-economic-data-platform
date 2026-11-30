-- Quarterly and annual value added by industry, cleaned.
select
    industry,
    -- '2025-Q3' -> a real quarter start date; annual rows keep null.
    case
        when is_quarter then
            make_date(
                cast(split_part(period, '-', 1) as int),
                (cast(replace(split_part(period, '-', 2), 'Q', '') as int) - 1) * 3 + 1,
                1
            )
    end as quarter_date,
    case when is_quarter then null
         else make_date(cast(period as int), 1, 1)
    end as year_date,
    period,
    is_quarter,
    value_mdt,
    source_file
from {{ source('raw', 'gdp_value_added') }}
where value_mdt is not null
