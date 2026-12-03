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
        case
            -- The IMF MET source reports a few months in millions while the
            -- series metadata says UNIT_MULT=9 (billions). Correct values are
            -- ~2-9 and the bad months are ~4000-9000, so scale those down.
            when dataset = 'met' and abs(obs_value) >= 1000 then obs_value / 1000.0
            else obs_value
        end as value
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
    value,
    'TND' as unit,
    case unit_mult
        when 9 then 'billions'
        when 6 then 'millions'
        when 3 then 'thousands'
        else 'units'
    end as scale,
    'monetary' as measure_type,
    'IMF SDMX' as source
from base
where period_date is not null
