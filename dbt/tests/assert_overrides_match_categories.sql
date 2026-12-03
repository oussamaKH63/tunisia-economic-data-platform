-- Every category override must point at a real (dataset, category) pair.
select o.dataset, o.category
from {{ ref('category_unit_overrides') }} o
left join (
    select distinct dataset, category
    from {{ ref('stg_ins_wide_long') }}
) s
    on s.dataset = o.dataset
    and s.category = o.category
where s.dataset is null
