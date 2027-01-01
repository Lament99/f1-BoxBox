"""Each test is a small race where the right answer can be worked out by hand."""

from datetime import datetime, timedelta

import pytest

from boxbox.warehouse import DataCheckError


def test_undercut_that_works(race, undercuts):
    # B starts 2 s behind A and stops first. While B is on new tyres, A loses 3 s on lap 6.
    race.car(1, "AAA", "Red", 0, stops={6: 20}, slow={6: 3})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    [row] = undercuts(race)
    assert (row["attacker"], row["defender"]) == ("BBB", "AAA")
    assert (row["attacker_lap"], row["defender_lap"], row["response_laps"]) == (5, 6, 1)
    assert row["gap_before_s"] == 2
    assert row["gained_s"] == 3
    assert row["lead_after_s"] == 1
    assert row["worked"]
    assert row["excluded_because"] is None


def test_undercut_that_falls_short(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={6: 20}, slow={6: 1})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    [row] = undercuts(race)
    assert not row["worked"]
    assert row["lead_after_s"] == -1
    assert row["gained_s"] == 1


def test_gain_from_a_faster_stop_is_reported(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={6: 22.5})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    [row] = undercuts(race)
    assert row["gained_s"] == row["gained_in_pits_s"] == 2.5


def test_tyre_age_and_compounds(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={7: 20}, tyres=("SOFT", "MEDIUM"))
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    [row] = undercuts(race)
    assert (row["attacker_old_tyre_laps"], row["defender_old_tyre_laps"]) == (5, 7)
    assert (row["attacker_old_compound"], row["attacker_new_compound"]) == ("MEDIUM", "HARD")
    assert (row["defender_old_compound"], row["defender_new_compound"]) == ("SOFT", "MEDIUM")


@pytest.mark.parametrize(
    ("gap", "defender_stop"),
    [
        (5.5, 6),  # too far back to be attacking
        (2, 5),  # same lap: no undercut
        (2, 11),  # six laps later: a different strategy, not a response
    ],
)
def test_not_an_attempt(race, undercuts, gap, defender_stop):
    race.car(1, "AAA", "Red", 0, stops={defender_stop: 20})
    race.car(2, "BBB", "Blue", gap, stops={5: 20})
    assert undercuts(race) == []


def test_defender_who_already_stopped_is_ignored(race, undercuts):
    # A stopped on lap 4, so B stopping on lap 5 is a reply, not an attack.
    race.car(1, "AAA", "Red", 0, stops={4: 1, 7: 20})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    assert undercuts(race) == []


@pytest.mark.parametrize(
    ("text", "flag"),
    [
        ("SAFETY CAR DEPLOYED", None),
        ("VIRTUAL SAFETY CAR DEPLOYED", None),
        ("VSC DEPLOYED", None),
        ("RED FLAG", "RED"),
        ("RED FLAG - RACE SUSPENDED", None),
    ],
)
def test_neutralised_race_is_excluded(race, undercuts, text, flag):
    race.car(1, "AAA", "Red", 0, stops={6: 20})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    race.message(5.5 * 90, text, flag)
    [row] = undercuts(race)
    assert row["excluded_because"] == "safety car or red flag"


def test_race_with_missing_laps_fails_the_checks(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={6: 20})
    race.car(2, "BBB", "Blue", 2, stops={5: 20})
    race.rows["laps"] = [r for r in race.rows["laps"] if r["lap_number"] not in (2, 3)]
    with pytest.raises(DataCheckError, match="most_races_are_complete"):
        undercuts(race)


def test_unknown_safety_car_wording_stops_the_pipeline(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={6: 20})
    race.message(100, "SC OUT", category="SafetyCar")
    with pytest.raises(DataCheckError, match="safety_cars_are_recognised"):
        undercuts(race)


def test_early_safety_car_does_not_exclude_a_later_attempt(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={9: 20})
    race.car(2, "BBB", "Blue", 2, stops={8: 20})
    race.message(90, "SAFETY CAR DEPLOYED").message(200, "SAFETY CAR IN THIS LAP")
    [row] = undercuts(race)
    assert row["excluded_because"] is None


def test_other_exclusions(race, undercuts):
    race.car(1, "AAA", "Red", 0, stops={6: 20})
    race.car(2, "BBB", "Red", 2, stops={5: 20})
    race.car(3, "CCC", "Green", 30, stops={6: 20}, tyres=("MEDIUM", "INTERMEDIATE"))
    race.car(4, "DDD", "Blue", 32, stops={5: 20})
    race.car(5, "EEE", "Pink", 60, stops={6: 50})
    race.car(6, "FFF", "Blue", 62, stops={5: 20})
    race.car(7, "GGG", "Pink", 80, stops={6: 20})
    race.car(8, "HHH", "Blue", 82, stops={5: 20}, slow={7: 40})
    reasons = {r["attacker"]: r["excluded_because"] for r in undercuts(race)}
    assert reasons == {
        "BBB": "team-mates",
        "DDD": "wet tyres",
        "FFF": "penalty or repair at a stop",
        "HHH": "incident on track",
    }


def test_one_wrong_lap_start_is_outvoted(race, undercuts):
    # As seen in real data: C, running between A and B, has one lap start recorded 28 s late.
    race.car(1, "AAA", "Red", 0, stops={9: 20})
    race.car(3, "CCC", "Green", 1)
    race.car(2, "BBB", "Blue", 2, stops={8: 20})
    [bad] = [r for r in race.rows["laps"] if (r["driver_number"], r["lap_number"]) == (3, 8)]
    late = datetime.fromisoformat(bad["date_start"]) + timedelta(seconds=28)
    bad["date_start"] = late.isoformat()
    # C is still directly ahead of B, and never stops, so B is not attacking A.
    assert undercuts(race) == []
