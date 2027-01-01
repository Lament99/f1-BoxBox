-- One row per pit stop, on the lap the car came in. Tyres come from the stints either side.
create or replace table stg_stops as
with stops as (
    select session_key, driver_number, lap_number, max(lane_duration) as lane_s
    from raw.pit
    where lap_number is not null
    group by all
)
select
    s.session_key,
    s.driver_number,
    s.lap_number,
    s.lane_s,
    before.compound as old_compound,
    before.tyre_age_at_start + s.lap_number - before.lap_start + 1 as old_tyre_laps,
    after.compound as new_compound
from stops as s
left join raw.stints as before
    on before.session_key = s.session_key
    and before.driver_number = s.driver_number
    and s.lap_number between before.lap_start and before.lap_end
left join raw.stints as after
    on after.session_key = s.session_key
    and after.driver_number = s.driver_number
    and s.lap_number + 1 between after.lap_start and after.lap_end
qualify row_number() over (
    partition by s.session_key, s.driver_number, s.lap_number
    order by before.stint_number desc, after.stint_number desc
) = 1;
