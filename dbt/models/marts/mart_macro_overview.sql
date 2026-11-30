-- Annual macro overview: GDP, unemployment, employment and trade balance.
-- Inflation is available monthly (see stg_inflation); annual CPI model TBD.
with gdp as (
    select
        cast(split_part(period, '-', 1) as int) as year,
        sum(value_mdt) as gdp_mdt
    from {{ ref('stg_gdp_value_added') }}
    where not is_quarter
      and industry ilike 'Produit Int%'
    group by cast(split_part(period, '-', 1) as int)
),

unemployment as (
    select year, unemployment_rate_pct
    from {{ ref('stg_unemployment') }}
),

employment as (
    select year, employed_persons
    from {{ ref('stg_employment') }}
),

trade as (
    select
        year,
        exports_mdt,
        imports_mdt,
        trade_balance_mdt
    from {{ ref('stg_trade_balance') }}
)

select
    coalesce(g.year, u.year, t.year) as year,
    g.gdp_mdt,
    u.unemployment_rate_pct,
    e.employed_persons,
    t.exports_mdt,
    t.imports_mdt,
    t.trade_balance_mdt
from gdp g
full outer join unemployment u on u.year = g.year
full outer join employment   e on e.year = coalesce(g.year, u.year)
full outer join trade        t on t.year = coalesce(g.year, u.year)
order by year
