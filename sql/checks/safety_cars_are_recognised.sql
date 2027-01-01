-- Every safety car message must be one the models understand. If race control changes its
-- wording, fail here instead of counting stops under a safety car as undercuts.
select session_key, date, message
from raw.race_control
where category = 'SafetyCar'
  and not regexp_matches(
      message,
      '^((VIRTUAL )?SAFETY CAR|VSC) (DEPLOYED|ENDING|IN THIS LAP|THROUGH THE PIT LANE)'
  );
