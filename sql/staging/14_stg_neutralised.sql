-- Periods when racing was suspended: safety car, virtual safety car, red flag.
-- Each runs from its start message to the next message that ends one, plus two minutes for
-- the field to get back to speed. With no end message it runs to the end of the race.
-- Race control changed its wording over the years ("VIRTUAL SAFETY CAR" became "VSC");
-- checks/safety_cars_are_recognised.sql fails if it changes again.
create or replace table stg_neutralised as
with messages as (
    select
        session_key,
        date as sent_at,
        case
            when flag = 'RED' or message like 'RED FLAG%' then 'red flag'
            when message like 'VIRTUAL SAFETY CAR DEPLOYED%'
                or message like 'VSC DEPLOYED%' then 'virtual safety car'
            when message like 'SAFETY CAR DEPLOYED%' then 'safety car'
        end as starts,
        message like '%SAFETY CAR IN THIS LAP%'
            or message like '%SAFETY CAR ENDING%'
            or message like 'VSC ENDING%'
            or message like 'GREEN LIGHT - PIT EXIT OPEN%' as is_end
    from raw.race_control
)
select
    s.session_key,
    s.starts as kind,
    s.sent_at as started_at,
    coalesce(
        min(e.sent_at) + interval 2 minute,
        s.sent_at + interval 6 hour
    ) as ended_at
from messages as s
left join messages as e
    on e.session_key = s.session_key and e.is_end and e.sent_at > s.sent_at
where s.starts is not null
group by s.session_key, s.starts, s.sent_at;
