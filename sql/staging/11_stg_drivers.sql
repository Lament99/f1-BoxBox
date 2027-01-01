-- One row per driver and race: teams and numbers change between races.
create or replace table stg_drivers as
select
    session_key,
    driver_number,
    any_value(name_acronym) as driver,
    any_value(team_name) as team
from raw.drivers
group by all;
