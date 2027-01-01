-- One row per Grand Prix, with how much of its timing OpenF1 has. A few races are missing many
-- laps, or have no pit stops at all (the first six of 2023). Attempts there would go unseen, so
-- a race with under 95% of its laps or no stops is marked incomplete and not counted.
create or replace table stg_races as
with driven as (
    select session_key, driver_number, max(lap_number) as laps
    from raw.laps
    group by all
),
expected as (
    select session_key, sum(laps) as laps from driven group by all
),
recorded as (
    select session_key, count(distinct (driver_number, lap_number)) as laps
    from raw.laps
    group by all
)
select
    s.session_key,
    s.year as season,
    s.circuit_short_name as circuit,
    s.country_name as country,
    s.date_start as started_at,
    row_number() over (partition by s.year order by s.date_start) as race_number,
    round(r.laps / e.laps, 4) as lap_coverage,
    coalesce(r.laps / e.laps, 0) >= 0.95
        and exists (select 1 from raw.pit as p where p.session_key = s.session_key) as is_complete
from raw.sessions as s
left join expected as e using (session_key)
left join recorded as r using (session_key);
