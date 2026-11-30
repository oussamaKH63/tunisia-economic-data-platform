-- Quarterly and annual value added by industry, cleaned.
select
    industry,
    -- '2025-Q3' -> a real quarter date; annual rows keep null.
    case
        when is_quarter then
            to_date(
                split_part(period, '-', 1) || '-'
                    || ((cast(split_part(period, '-', 2) as int) - 1) * 3 + 1),
                'YYYY-MM-DD'
            )
    end as quarter_date,
    case when is_quarter then null
         else to_date(period || '-01-01', 'YYYY-MM-DD')
    end as year_date,
    period,
    is_quarter,
    value_mdt,
    source_file
from {{ source('raw', 'gdp_value_added') }}
where value_mdt is not null
