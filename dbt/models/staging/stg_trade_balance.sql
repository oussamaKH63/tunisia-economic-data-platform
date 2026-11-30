-- Annual trade balance: exports, imports, and balance in millions of dinars.
-- Pivot wide -> long using UNION ALL (Postgres doesn't support UNPIVOT).
with years as (
    select category, '2017' as year, "2017"::double precision as value_mdt from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2018',          "2018"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2019',          "2019"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2020',          "2020"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2021',          "2021"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2022',          "2022"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2023',          "2023"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2024',          "2024"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} union all
    select category, '2025',          "2025"::double precision from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }}
)

select
    year::int,
    max(case when category ilike '%xport%' and category ilike '%total%'
             then value_mdt end) as exports_mdt,
    max(case when category ilike '%mport%' and category ilike '%total%'
             then value_mdt end) as imports_mdt,
    max(case when category ilike '%balance%' or category ilike '%solde%'
             then value_mdt end) as trade_balance_mdt
from years
where value_mdt is not null
group by year
order by year
