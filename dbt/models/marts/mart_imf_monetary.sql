-- Tidy IMF monetary series with real dates, readable units and indicator
-- names. Covers broad money, interest rates and the central bank survey.
-- The IMF API returns levels in base currency units while SCALE states the
-- presentation multiplier, so monetary levels are divided by 10^SCALE.
{{ config(materialized='table') }}

with base as (
    select
        dataset,
        country,
        indicator,
        unit,
        frequency,
        scale,
        type_of_transformation,
        time_period,
        obs_value,
        case
            when frequency = 'A' then
                make_date(time_period::int, 1, 1)
            when frequency = 'Q' then
                make_date(
                    split_part(time_period, '-', 1)::int,
                    (right(time_period, 1)::int - 1) * 3 + 1,
                    1
                )
            when frequency = 'M' then
                make_date(
                    split_part(time_period, '-', 1)::int,
                    replace(split_part(time_period, '-', 2), 'M', '')::int,
                    1
                )
        end as period_date,
        case frequency
            when 'A' then 'annual'
            when 'Q' then 'quarterly'
            when 'M' then 'monthly'
        end as period_type,
        obs_value as raw_value
    from {{ ref('stg_imf_mfs_long') }}
    where time_period is not null
),

typed as (
    select
        base.*,
        case
            when base.type_of_transformation = 'PCH_CP_A_PT' then 'percentage'
            when base.unit is null and base.indicator like '%\_PT' then 'percentage'
            else 'monetary'
        end as measure_type,
        case
            when base.unit = 'XDC' then 'TND'
            when base.unit = 'USD' then 'USD'
            when base.type_of_transformation = 'XDC' then 'TND'
            when base.type_of_transformation = 'USD' then 'USD'
            when base.type_of_transformation = 'PCH_CP_A_PT' then '%'
            when base.unit is null and base.indicator like '%\_PT' then '%'
            else coalesce(base.unit, '')
        end as unit_label,
        case base.scale::int
            when 3 then 'thousands'
            when 6 then 'millions'
            when 9 then 'billions'
            else 'units'
        end as scale_label
    from base
)

select
    typed.dataset,
    typed.country,
    typed.indicator,
    labels.indicator_name,
    typed.unit as unit_code,
    typed.scale as scale_code,
    typed.type_of_transformation,
    typed.frequency,
    typed.time_period,
    typed.period_date,
    typed.period_type,
    extract(year from typed.period_date)::int as year,
    extract(quarter from typed.period_date)::int as quarter,
    extract(month from typed.period_date)::int as month,
    case
        when typed.measure_type = 'monetary' and typed.scale::int in (3, 6, 9)
            then typed.raw_value / power(10, typed.scale::int)
        else typed.raw_value
    end as value,
    typed.unit_label as unit,
    typed.scale_label as scale,
    typed.measure_type,
    'IMF SDMX (MFS)' as source
from typed
left join {{ ref('imf_indicator_labels') }} as labels
    on labels.dataset = typed.dataset
   and labels.indicator = typed.indicator
where typed.period_date is not null
