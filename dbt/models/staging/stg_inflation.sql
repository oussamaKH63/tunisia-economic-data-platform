-- Monthly inflation rates (glissement annuel) pivoted to long format.
-- The raw table has one row per category, one column per "Month YYYY".
-- We extract the 'Ensemble' (all-items) row across all available months.
with monthly as (
    select
        category,
        month_label,
        value
    from {{ source('raw', 'inflation_glissement_annuel') }}
    cross join lateral (
        values
            ('février 2026',   "février 2026"),
            ('mars 2026',      "mars 2026"),
            ('avril 2026',     "avril 2026"),
            ('mai 2026',       "mai 2026"),
            ('juin 2026',      "juin 2026"),
            ('juillet 2026',   "juillet 2026"),
            ('août 2026',      "août 2026"),
            ('septembre 2026', "septembre 2026"),
            ('octobre 2026',   "octobre 2026")
    ) as t(month_label, value)
)

select
    to_date(month_label, 'Month YYYY') as observation_date,
    value::double precision as inflation_rate_pct,
    category
from monthly
where category = 'Ensemble'
  and value is not null
  and trim(value) not in ('--', '-', '')
order by observation_date
