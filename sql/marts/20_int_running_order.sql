-- Who was directly ahead at the end of each lap, and by how much.
-- Cars are compared on the same lap number, so lapped traffic does not count as "ahead".
create or replace table int_running_order as
select
    session_key,
    lap_number,
    driver_number,
    finished_at,
    rank() over w as position,
    lag(driver_number) over w as ahead_number,
    epoch_us(finished_at - lag(finished_at) over w) / 1e6 as gap_s
from stg_laps
where finished_at is not null
window w as (partition by session_key, lap_number order by finished_at, driver_number);
