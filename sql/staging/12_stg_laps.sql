-- One row per driver and lap, with the moment the car crossed the line to end it.
--
-- OpenF1's lap start times are sometimes wrong by many seconds, which would put a car in the
-- wrong place in the running order. So each crossing is worked out three ways:
--   1. when the next lap started
--   2. when this lap started, plus how long it took
--   3. when the lap after next started, minus how long the next lap took
-- With all three, the median is used, so one bad timestamp is outvoted. With fewer they must
-- agree within a second. If they do not, the crossing is left empty rather than guessed.
create or replace table stg_laps as
with laps as (
    select session_key, driver_number, lap_number, date_start, lap_duration
    from raw.laps
    qualify row_number() over (
        partition by session_key, driver_number, lap_number order by date_start nulls last
    ) = 1
),
estimates as (
    select
        l.session_key,
        l.driver_number,
        l.lap_number,
        l.lap_duration as lap_s,
        list_filter(
            [
                epoch_us(n1.date_start),
                epoch_us(l.date_start) + round(l.lap_duration * 1e6)::bigint,
                epoch_us(n2.date_start) - round(n1.lap_duration * 1e6)::bigint
            ],
            lambda t: t is not null
        ) as crossings_us
    from laps as l
    left join laps as n1
        on n1.session_key = l.session_key
        and n1.driver_number = l.driver_number
        and n1.lap_number = l.lap_number + 1
    left join laps as n2
        on n2.session_key = l.session_key
        and n2.driver_number = l.driver_number
        and n2.lap_number = l.lap_number + 2
)
select
    session_key,
    driver_number,
    lap_number,
    lap_s,
    case
        when len(crossings_us) = 3
            or list_max(crossings_us) - list_min(crossings_us) <= 1000000
            then make_timestamptz(list_median(crossings_us)::bigint)
    end as finished_at,
    list_max(crossings_us) - list_min(crossings_us) > 1000000 as had_bad_timestamp
from estimates;
