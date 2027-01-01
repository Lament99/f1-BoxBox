select session_key, driver_number, lap_number, count(*) as n
from stg_laps group by all having n > 1;
