-- One row per undercut attempt.
--
-- An attempt: the attacker is within 5 s of the car ahead at the end of a lap and pits at the
-- end of the next one. The defender stays out, then stops within the following 5 laps.
-- It worked if the attacker is ahead once the defender has completed an out-lap.
--
-- excluded_because is null for attempts that count. The rest are kept so that every
-- exclusion can be checked.
create or replace table fct_undercuts as
with typical_stop as (
    select session_key, median(lane_s) as median_lane_s
    from stg_stops
    group by all
),
pairs as (
    select
        a.session_key,
        a.driver_number as attacker_number,
        o.ahead_number as defender_number,
        a.lap_number as attacker_lap,
        o.position as attacker_position,
        o.gap_s as gap_before_s,
        o.finished_at as window_start,
        a.lane_s as attacker_lane_s,
        a.old_compound as attacker_old_compound,
        a.new_compound as attacker_new_compound,
        a.old_tyre_laps as attacker_old_tyre_laps,
        (
            select min(d.lap_number)
            from stg_stops as d
            where d.session_key = a.session_key
              and d.driver_number = o.ahead_number
              and d.lap_number >= a.lap_number - 1
        ) as defender_lap
    from stg_stops as a
    inner join int_running_order as o
        on o.session_key = a.session_key
        and o.driver_number = a.driver_number
        and o.lap_number = a.lap_number - 1
    where o.gap_s <= 5
),
attempts as (
    select
        p.*,
        d.lane_s as defender_lane_s,
        d.old_compound as defender_old_compound,
        d.new_compound as defender_new_compound,
        d.old_tyre_laps as defender_old_tyre_laps,
        af.finished_at as attacker_after,
        df.finished_at as defender_after,
        exists (
            select 1 from stg_stops as again
            where again.session_key = p.session_key
              and again.driver_number = p.attacker_number
              and again.lap_number > p.attacker_lap
              and again.lap_number <= p.defender_lap + 1
        ) as attacker_stopped_again
    from pairs as p
    inner join stg_stops as d
        on d.session_key = p.session_key
        and d.driver_number = p.defender_number
        and d.lap_number = p.defender_lap
    left join stg_laps as af
        on af.session_key = p.session_key
        and af.driver_number = p.attacker_number
        and af.lap_number = p.defender_lap + 1
    left join stg_laps as df
        on df.session_key = p.session_key
        and df.driver_number = p.defender_number
        and df.lap_number = p.defender_lap + 1
    where p.defender_lap between p.attacker_lap + 1 and p.attacker_lap + 5
)
select
    r.season,
    r.race_number,
    r.circuit,
    t.session_key,
    t.attacker_lap,
    t.defender_lap,
    t.defender_lap - t.attacker_lap as response_laps,
    att.driver as attacker,
    att.team as attacker_team,
    def.driver as defender,
    def.team as defender_team,
    t.attacker_position,
    round(t.gap_before_s, 3) as gap_before_s,
    -- Positive: the attacker is now ahead by this much.
    round(epoch_us(t.defender_after - t.attacker_after) / 1e6, 3) as lead_after_s,
    round(t.gap_before_s + epoch_us(t.defender_after - t.attacker_after) / 1e6, 3) as gained_s,
    -- The part of the gain that came from a quicker trip through the pit lane.
    round(t.defender_lane_s - t.attacker_lane_s, 3) as gained_in_pits_s,
    t.attacker_old_compound,
    t.attacker_new_compound,
    t.attacker_old_tyre_laps,
    t.defender_old_compound,
    t.defender_new_compound,
    t.defender_old_tyre_laps,
    t.attacker_after < t.defender_after as worked,
    case
        when not r.is_complete then 'race data incomplete'
        when t.attacker_after is null or t.defender_after is null then 'no lap time after the stops'
        when exists (
            select 1 from stg_neutralised as n
            where n.session_key = t.session_key
              and n.started_at < greatest(t.attacker_after, t.defender_after)
              and n.ended_at > t.window_start
        ) then 'safety car or red flag'
        when list_has_any(
            [t.attacker_old_compound, t.attacker_new_compound,
             t.defender_old_compound, t.defender_new_compound],
            ['INTERMEDIATE', 'WET']
        ) then 'wet tyres'
        when t.attacker_stopped_again then 'attacker stopped again'
        when att.team = def.team then 'team-mates'
        when greatest(t.attacker_lane_s, t.defender_lane_s) > ts.median_lane_s + 15
            then 'penalty or repair at a stop'
        -- More than 15 s won or lost outside the pits is a spin or a failing car, not strategy.
        when abs(
            t.gap_before_s
            + epoch_us(t.defender_after - t.attacker_after) / 1e6
            - (t.defender_lane_s - t.attacker_lane_s)
        ) > 15 then 'incident on track'
    end as excluded_because
from attempts as t
inner join stg_races as r using (session_key)
inner join typical_stop as ts using (session_key)
left join stg_drivers as att
    on att.session_key = t.session_key and att.driver_number = t.attacker_number
left join stg_drivers as def
    on def.session_key = t.session_key and def.driver_number = t.defender_number
order by r.season, r.race_number, t.attacker_lap, attacker;
