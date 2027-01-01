-- A handful of laps have no usable timing. More than 1% in a complete race means the feed broke.
-- The last three laps are ignored: they have no later laps to fall back on, and few stops.
select l.session_key, avg((l.finished_at is null)::int) as share_missing
from stg_laps as l
inner join stg_races as r using (session_key)
where r.is_complete
  and l.lap_number <= (
      select max(m.lap_number) - 3 from stg_laps as m where m.session_key = l.session_key
  )
group by all
having share_missing > 0.01;
