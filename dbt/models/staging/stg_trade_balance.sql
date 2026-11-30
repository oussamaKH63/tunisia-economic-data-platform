-- Annual trade balance: exports, imports, and balance in millions of dinars.
-- The raw table is wide (one column per year); unpivot dynamically so new
-- years flow through without editing this model.
with unpivoted as (
    select
        category,
        year_label,
        raw_value
    from {{ source('raw', 'balance_commerciale_annuelle_millions_de_dinars') }} as src,
    lateral jsonb_each_text(to_jsonb(src) - 'category') as x(year_label, raw_value)
)

select
    cast(year_label as int) as year,
    max(case when category ilike '%xport%' then cast(raw_value as double precision) end) as exports_mdt,
    max(case when category ilike '%mport%' then cast(raw_value as double precision) end) as imports_mdt,
    max(case when category ilike '%balance%' or category ilike '%solde%'
             then cast(raw_value as double precision) end) as trade_balance_mdt
from unpivoted
where year_label ~ '^[0-9]{4}$'
  and raw_value is not null
  and trim(raw_value) not in ('--', '-', '')
group by 1
order by 1
