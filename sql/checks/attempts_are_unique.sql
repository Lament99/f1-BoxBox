select session_key, attacker, attacker_lap, count(*) as n
from fct_undercuts group by all having n > 1;
