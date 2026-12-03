-- MET monthly trade is in billions; a handful of source months arrive in
-- millions and are scaled down in mart_imf_series. Fail if any remain large.
select *
from {{ ref('mart_imf_series') }}
where dataset = 'met'
  and abs(value) >= 100
