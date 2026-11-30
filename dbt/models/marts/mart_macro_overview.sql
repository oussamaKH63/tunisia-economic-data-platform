-- Annual macro overview: GDP, unemployment, employment and trade balance.
-- Inflation is available monthly (see stg_inflation); annual CPI model TBD.
with gdp as (
    select
        cast(split_part(period, '-', 1) as int) as year,
        sum(value_mdt) as gdp_mdt
    from {{ ref('stg_gdp_value_added') }}
    where not is_quarter
      and trim(industry) = 'Produit Intérieur Brut'
    group by 1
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
),

years as (
    select year from gdp
    union
    select year from unemployment
    union
    select year from employment
    union
    select year from trade
)

select
    y.year,
    g.gdp_mdt,
    u.unemployment_rate_pct,
    e.employed_persons,
    t.exports_mdt,
    t.imports_mdt,
    t.trade_balance_mdt
from years y
left join gdp          g on g.year = y.year
left join unemployment u on u.year = y.year
left join employment   e on e.year = y.year
left join trade        t on t.year = y.year
order by y.year
