-- One row per headline indicator: latest value, the previous observation and
-- the same period a year earlier (null when the source is too short).
{{ config(materialized='table') }}

with gdp as (
    select quarter, value_mdt
    from {{ ref('mart_gdp_decomposition') }}
    where component = 'Produit Intérieur Brut PIB'
),

fx_months as (
    select
        series,
        date_trunc('month', period_date)::date as period_date,
        avg(value) as value
    from {{ ref('mart_bct_indicators') }}
    where dataset = 'bct_exchange_rates'
      and series in ('Euro', 'Dollar US')
    group by 1, 2
),

observations as (
    select
        1 as sort_order,
        'Real GDP growth (year on year)' as indicator,
        '%' as unit,
        'quarterly' as period_type,
        g.quarter as period_date,
        (g.value_mdt / y.value_mdt - 1) * 100 as value,
        'INS' as source
    from gdp g
    join gdp y on y.quarter = (g.quarter - interval '1 year')::date

    union all
    select 2, 'Inflation (year on year)', '%', 'monthly', period_date, value, 'INS'
    from {{ ref('mart_sector_indicators') }}
    where dataset = 'inflation_glissement_annuel'
      and category = 'Ensemble'

    union all
    select 3, 'Policy rate', '%', 'monthly', period_date, value, 'BCT'
    from {{ ref('mart_bct_indicators') }}
    where dataset = 'bct_policy_rate'

    union all
    -- Monthly averages; the month of the latest quote may be incomplete.
    select
        case series when 'Euro' then 4 else 5 end,
        case series when 'Euro' then 'EUR/TND (monthly average)' else 'USD/TND (monthly average)' end,
        'TND', 'monthly', period_date, value, 'BCT'
    from fx_months
    where period_date < (select max(period_date) from fx_months)

    union all
    select 6, 'Trade balance (monthly)', 'TND million', 'monthly', period_date, value, 'INS'
    from {{ ref('mart_sector_indicators') }}
    where dataset = 'balance_commerciale_mensuelle_millions_de_dinars'
      and category = 'Balance commerciale'

    union all
    -- The Fiscal Monitor does not flag its projections, so the last actual
    -- year is set by hand. It may still be an IMF estimate.
    select 7, 'Public debt', '% of GDP', 'annual', period_date, value, 'IMF Fiscal Monitor'
    from {{ ref('mart_imf_fiscal') }}
    where indicator = 'G63G_S13_POGDP_PT'
      and year <= {{ var('fiscal_last_actual_year') }}

    union all
    select 8, 'Unemployment rate', '%', 'annual', make_date(year, 1, 1), unemployment_rate_pct, 'IMF'
    from {{ ref('mart_macro_overview') }}
    where unemployment_rate_pct is not null

    union all
    select 9, 'Net foreign assets', 'TND million', 'monthly', period_date, value, 'BCT'
    from {{ ref('mart_bct_indicators') }}
    where dataset = 'bct_monetary_aggregates'
      and series = 'AVOIRS EXTERIEURS NETS'
),

ranked as (
    select
        *,
        lag(value) over w as previous_value,
        lag(period_date) over w as previous_period_date,
        row_number() over (partition by indicator order by period_date desc) as recency
    from observations
    window w as (partition by indicator order by period_date)
)

select
    r.sort_order,
    r.indicator,
    r.value,
    r.unit,
    r.period_type,
    r.period_date,
    case r.period_type
        when 'annual' then to_char(r.period_date, 'YYYY')
        when 'quarterly' then to_char(r.period_date, 'YYYY-"Q"Q')
        else to_char(r.period_date, 'YYYY-MM')
    end as period_label,
    r.previous_value,
    r.previous_period_date,
    r.value - r.previous_value as change_from_previous,
    y.value as year_ago_value,
    r.value - y.value as change_from_year_ago,
    r.source
from ranked r
left join observations y
    on y.indicator = r.indicator
    and y.period_date = (r.period_date - interval '1 year')::date
where r.recency = 1
