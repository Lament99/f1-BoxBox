-- A car cannot finish a lap before it finished the previous one.
select * from (
    select session_key, driver_number, lap_number, finished_at,
        lag(finished_at) over (
            partition by session_key, driver_number order by lap_number
        ) as previous
    from stg_laps
) where finished_at <= previous;
