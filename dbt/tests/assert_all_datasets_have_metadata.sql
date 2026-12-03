-- Every dataset in the long INS model must have unit metadata.
select distinct s.dataset
from {{ ref('stg_ins_wide_long') }} s
left join {{ ref('dataset_metadata') }} m
    on m.dataset = s.dataset
where m.dataset is null
