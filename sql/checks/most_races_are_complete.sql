-- The odd incomplete race is left out. If more than 1 in 10 are, something bigger is wrong.
select count(*) as races, avg(is_complete::int) as share_complete
from stg_races
having share_complete < 0.9;
