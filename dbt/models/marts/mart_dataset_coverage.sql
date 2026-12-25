-- One row per dataset with coverage and freshness metrics: how much data,
-- which periods and units, how recent the last observation is, and whether
-- it looks stale for its frequency.
{{ config(materialized='table') }}

with sector as (
    select
        'sector' as mart,
        sector,
        dataset,
        count(*) as rows,
        count(distinct category) as series,
        count(distinct period_date) as periods,
        string_agg(distinct period_type, ', ' order by period_type) as period_types,
        min(period_date) as first_period,
        max(period_date) filter (where period_date <= current_date) as last_observed_period,
        max(period_date) as last_period,
        min(extract(year from period_date))::int as first_year,
        max(extract(year from period_date))::int as last_year,
        count(*) filter (where value is null) as null_values,
        string_agg(distinct unit, ', ' order by unit) as units,
        string_agg(distinct scale, ', ' order by scale) as scales,
        string_agg(distinct measure_type, ', ' order by measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_sector_indicators') }}
    group by sector, dataset
),

imf as (
    select
        'imf' as mart,
        'external' as sector,
        dataset,
        count(*) as rows,
        count(distinct indicator) as series,
        count(distinct period_date) as periods,
        string_agg(distinct period_type, ', ' order by period_type) as period_types,
        min(period_date) as first_period,
        max(period_date) filter (where period_date <= current_date) as last_observed_period,
        max(period_date) as last_period,
        min(extract(year from period_date))::int as first_year,
        max(extract(year from period_date))::int as last_year,
        count(*) filter (where value is null) as null_values,
        string_agg(distinct unit, ', ' order by unit) as units,
        string_agg(distinct scale, ', ' order by scale) as scales,
        string_agg(distinct measure_type, ', ' order by measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_imf_series') }}
    group by dataset
),

monetary as (
    select
        'monetary' as mart,
        'monetary' as sector,
        dataset,
        count(*) as rows,
        count(distinct indicator) as series,
        count(distinct period_date) as periods,
        string_agg(distinct period_type, ', ' order by period_type) as period_types,
        min(period_date) as first_period,
        max(period_date) filter (where period_date <= current_date) as last_observed_period,
        max(period_date) as last_period,
        min(extract(year from period_date))::int as first_year,
        max(extract(year from period_date))::int as last_year,
        count(*) filter (where value is null) as null_values,
        string_agg(distinct unit, ', ' order by unit) as units,
        string_agg(distinct scale, ', ' order by scale) as scales,
        string_agg(distinct measure_type, ', ' order by measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_imf_monetary') }}
    group by dataset
),

fiscal as (
    select
        'fiscal' as mart,
        'fiscal' as sector,
        dataset,
        count(*) as rows,
        count(distinct indicator) as series,
        count(distinct period_date) as periods,
        string_agg(distinct period_type, ', ' order by period_type) as period_types,
        min(period_date) as first_period,
        max(period_date) filter (where period_date <= current_date) as last_observed_period,
        max(period_date) as last_period,
        min(extract(year from period_date))::int as first_year,
        max(extract(year from period_date))::int as last_year,
        count(*) filter (where value is null) as null_values,
        string_agg(distinct unit, ', ' order by unit) as units,
        string_agg(distinct scale, ', ' order by scale) as scales,
        string_agg(distinct measure_type, ', ' order by measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_imf_fiscal') }}
    group by dataset
),

bct as (
    select
        'bct' as mart,
        sector,
        dataset,
        count(*) as rows,
        count(distinct series) as series,
        count(distinct period_date) as periods,
        string_agg(distinct period_type, ', ' order by period_type) as period_types,
        min(period_date) as first_period,
        max(period_date) filter (where period_date <= current_date) as last_observed_period,
        max(period_date) as last_period,
        min(year)::int as first_year,
        max(year)::int as last_year,
        count(*) filter (where value is null) as null_values,
        string_agg(distinct unit, ', ' order by unit) as units,
        string_agg(distinct scale, ', ' order by scale) as scales,
        string_agg(distinct measure_type, ', ' order by measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_bct_indicators') }}
    group by sector, dataset
),

gdp as (
    select
        'gdp' as mart,
        'gdp' as sector,
        'gdp_decomposition' as dataset,
        count(*) as rows,
        count(distinct component) as series,
        count(distinct quarter) as periods,
        'quarterly' as period_types,
        min(quarter) as first_period,
        max(quarter) filter (where quarter::date <= current_date) as last_observed_period,
        max(quarter) as last_period,
        min(year)::int as first_year,
        max(year)::int as last_year,
        count(*) filter (where value_mdt is null) as null_values,
        max(unit) as units,
        max(scale) as scales,
        max(measure_type) as measure_types,
        max(source) as source
    from {{ ref('mart_gdp_decomposition') }}
),

unioned as (
    select * from sector
    union all
    select * from imf
    union all
    select * from monetary
    union all
    select * from fiscal
    union all
    select * from bct
    union all
    select * from gdp
),

with_freshness as (
    select
        *,
        current_date as as_of,
        -- Freshness is measured against the latest *observed* period, not
        -- projections: IMF fiscal data carries forecast rows to 2031, which
        -- would otherwise make the dataset look permanently fresh (and can
        -- push months_since_last negative).
        coalesce(last_observed_period, last_period) as last_observed,
        (
            extract(year from age(current_date, coalesce(last_observed_period, last_period))) * 12
            + extract(month from age(current_date, coalesce(last_observed_period, last_period)))
        )::int as months_since_last,
        case
            when period_types like '%daily%' then 1
            when period_types like '%monthly%' then 6
            when period_types like '%quarterly%' then 12
            else 24
        end as stale_after_months,
        last_observed_period is not null
            and last_period > last_observed_period as has_projections
    from unioned
)

select
    f.*,
    f.months_since_last > f.stale_after_months as is_stale,
    l.label as dataset_label
from with_freshness f
left join {{ ref('dataset_labels') }} l
    on l.dataset = f.dataset
