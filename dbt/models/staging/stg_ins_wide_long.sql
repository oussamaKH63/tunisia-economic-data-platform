-- Unpivot every wide INS table (a `category` column plus one column per
-- period) into tidy long format. Period labels may be:
--   annual    '2020'
--   quarterly 'T1-2020', 'first-quarter 2024'
--   monthly   'juin 2026', 'June 2025', 'février 2026'
-- One row per (dataset, category, period).
{{ config(materialized='view') }}

{% set datasets = {
    'agriculture': [
        'agricultural_product_harvested',
        'aquaculture',
        'distribution_of_agricultural_land_by_type_of_use',
        'distribution_of_livestock_by_region',
        'evolution_of_the_area_sown_to_cereals',
        'harvested_area',
        'livestock_number',
        'marine_fisheries_live_weight_in_tons',
        'poultry_farming',
        'production_and_utilization_of_milk_on_the_farm',
        'structural_data_for_agriculture',
        'total_production_of_meat_by_type',
    ],
    'education': [
        'graduate_students',
        'regular_registered_students',
        'teaching_staff',
    ],
    'health': [
        'pharmacies',
        'private_health_infrastructure',
        'public_health_infrastructure',
    ],
    'infrastructure': [
        'general_indicators_of_infrastructure',
    ],
    'labor': [
        'annual_evolution_of_the_minimum_wage_48_hours_plan',
        'employed_by_industry',
        'evolution_of_active_population_by_sex',
        'evolution_of_job_placements_completed',
        'job_creation_evolution_by_sex',
        'monthly_evolution_of_the_minimum_wage_48_hours_plan',
        'received_job_requests',
    ],
    'pci': [
        'evolution_de_l_indice_des_prix_a_la_consommation_familiale_selo',
        'indice_annuel_des_prix_a_la_consommation_familiale_ipc_2015_100',
        'indice_mensuel_des_prix_a_la_consommation_familiale_ipc_2015_10',
        'inflation_glissement_annuel',
        'variations_des_indices_des_prix_a_la_consommation_ipc_2015_100',
    ],
    'social': [
        'extreme_poverty_rate_by_place_of_residence',
        'general_data',
        'general_data_1',
        'housing_structures_by_type',
        'poverty_rate_by_place_of_residence',
    ],
    'tourism': [
        'average_length_of_stay_days',
        'bed_capacity',
        'direct_tourism_jobs',
        'number_of_touristic_establishments',
        'touristic_foreign_exchange_earnings',
    ],
    'trade': [
        'balance_commerciale_annuelle_millions_de_dinars',
        'balance_commerciale_mensuelle_millions_de_dinars',
        'balance_commerciale_par_type_d_utilisation_a_l_export',
        'balance_commerciale_par_type_d_utilisation_a_l_import',
        'export_selon_groupement_sectoriel_d_activite',
        'export_selon_groupement_sectoriel_d_activite_cvs_cec',
        'import_selon_groupement_sectoriel_d_activite',
        'import_selon_groupement_sectoriel_d_activite_cvs_cec',
    ],
} %}

{% set ns = namespace(first=true) %}
{% for sector, tables in datasets.items() %}
{% for table in tables %}
{% if not ns.first %}union all{% endif %}
{% set ns.first = false %}
select
    '{{ sector }}' as sector,
    '{{ table }}' as dataset,
    t.category,
    trim(x.key) as period_label,
    p.period_type,
    p.period_date,
    cast(trim(x.value) as double precision) as value
from {{ source('raw', table) }} as t
cross join lateral jsonb_each_text(to_jsonb(t) - 'category') as x(key, value)
cross join lateral (
    select
        case
            when trim(x.key) ~ '^[0-9]{4}$' then 'annual'
            when trim(x.key) ~* '^T[1-4]-[0-9]{4}$' then 'quarterly'
            when trim(x.key) ~* '^(first|second|third|fourth)-quarter [0-9]{4}$' then 'quarterly'
            when trim(x.key) ~ '^[^- ]+ [0-9]{4}$' then 'monthly'
        end as period_type,
        case
            when trim(x.key) ~ '^[0-9]{4}$' then
                make_date(trim(x.key)::int, 1, 1)
            when trim(x.key) ~* '^T[1-4]-[0-9]{4}$' then
                make_date(
                    right(trim(x.key), 4)::int,
                    (substring(trim(x.key) from 2 for 1)::int - 1) * 3 + 1,
                    1
                )
            when trim(x.key) ~* '^first-quarter [0-9]{4}$' then
                make_date(right(trim(x.key), 4)::int, 1, 1)
            when trim(x.key) ~* '^second-quarter [0-9]{4}$' then
                make_date(right(trim(x.key), 4)::int, 4, 1)
            when trim(x.key) ~* '^third-quarter [0-9]{4}$' then
                make_date(right(trim(x.key), 4)::int, 7, 1)
            when trim(x.key) ~* '^fourth-quarter [0-9]{4}$' then
                make_date(right(trim(x.key), 4)::int, 10, 1)
            when trim(x.key) ~ '^[^- ]+ [0-9]{4}$' then
                make_date(
                    right(trim(x.key), 4)::int,
                    case lower(split_part(trim(x.key), ' ', 1))
                        when 'janvier' then 1 when 'january' then 1
                        when 'février' then 2 when 'fevrier' then 2 when 'february' then 2
                        when 'mars' then 3 when 'march' then 3
                        when 'avril' then 4 when 'april' then 4
                        when 'mai' then 5 when 'may' then 5
                        when 'juin' then 6 when 'june' then 6
                        when 'juillet' then 7 when 'july' then 7
                        when 'août' then 8 when 'aout' then 8 when 'august' then 8
                        when 'septembre' then 9 when 'september' then 9
                        when 'octobre' then 10 when 'october' then 10
                        when 'novembre' then 11 when 'november' then 11
                        when 'décembre' then 12 when 'decembre' then 12 when 'december' then 12
                    end,
                    1
                )
        end as period_date
) as p
where trim(x.value) ~ '^-?[0-9]+([.][0-9]+)?$'
  and p.period_date is not null
{% endfor %}
{% endfor %}
