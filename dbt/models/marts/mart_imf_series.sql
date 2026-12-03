-- Tidy IMF series with a real date and frequency label. Periods arrive as
-- annual ('2018'), quarterly ('2018-Q1') or monthly ('2014-01').
{{ config(materialized='table') }}

with base as (
    select distinct
        dataset,
        data_domain,
        ref_area,
        indicator,
        counterpart_area,
        freq,
        unit_mult,
        time_period,
        case
            when freq = 'A' then
                make_date(time_period::int, 1, 1)
            when freq = 'Q' then
                make_date(
                    split_part(time_period, '-', 1)::int,
                    (right(time_period, 1)::int - 1) * 3 + 1,
                    1
                )
            when freq = 'M' then
                make_date(
                    split_part(time_period, '-', 1)::int,
                    split_part(time_period, '-', 2)::int,
                    1
                )
        end as period_date,
        case freq
            when 'A' then 'annual'
            when 'Q' then 'quarterly'
            when 'M' then 'monthly'
        end as period_type,
        obs_value as value
    from {{ ref('stg_imf_long') }}
    where time_period is not null
)

select
    dataset,
    data_domain,
    ref_area,
    indicator,
    counterpart_area,
    freq,
    unit_mult,
    time_period,
    period_date,
    period_type,
    extract(year from period_date)::int as year,
    extract(quarter from period_date)::int as quarter,
    extract(month from period_date)::int as month,
    value
from base
where period_date is not null
