"""A tiny made-up race with known answers, written in OpenF1's format."""

from datetime import UTC, datetime, timedelta

import duckdb
import pytest

from boxbox import warehouse
from boxbox.config import Paths
from boxbox.extract import write_json

START = datetime(2024, 5, 5, 13, tzinfo=UTC)
LAPS = 12
LAP_S = 90.0


class Race:
    """Build a race by saying how far behind the leader's pace each car is on each lap."""

    def __init__(self, session_key: int = 1):
        self.key = session_key
        self.rows = {e: [] for e in ("drivers", "laps", "pit", "race_control", "stints")}
        self.message(0, "GREEN LIGHT - PIT EXIT OPEN", flag="GREEN")

    def car(self, number, name, team, start_gap, stops=None, slow=None, tyres=("MEDIUM", "HARD")):
        """stops: {lap: seconds in the pit lane}. slow: {lap: extra seconds on that lap}."""
        stops, slow = stops or {}, slow or {}
        self.rows["drivers"].append(
            {
                "session_key": self.key,
                "driver_number": number,
                "name_acronym": name,
                "team_name": team,
            }
        )
        at = START + timedelta(seconds=start_gap)
        for lap in range(1, LAPS + 1):
            duration = LAP_S + slow.get(lap, 0) + stops.get(lap - 1, 0)
            self.rows["laps"].append(
                {
                    "session_key": self.key,
                    "driver_number": number,
                    "lap_number": lap,
                    "date_start": at.isoformat(),
                    "lap_duration": duration,
                }
            )
            at += timedelta(seconds=duration)
        first = 1
        for i, last in enumerate([*sorted(stops), LAPS]):
            self.rows["stints"].append(
                {
                    "session_key": self.key,
                    "driver_number": number,
                    "stint_number": i + 1,
                    "lap_start": first,
                    "lap_end": last,
                    "compound": tyres[min(i, len(tyres) - 1)],
                    "tyre_age_at_start": 0,
                }
            )
            first = last + 1
        for lap, lane in stops.items():
            self.rows["pit"].append(
                {
                    "session_key": self.key,
                    "driver_number": number,
                    "lap_number": lap,
                    "lane_duration": lane,
                }
            )
        return self

    def message(self, seconds, text, flag=None, category=None):
        self.rows["race_control"].append(
            {
                "session_key": self.key,
                "date": (START + timedelta(seconds=seconds)).isoformat(),
                "category": category,
                "flag": flag,
                "message": text,
            }
        )
        return self

    def write(self, raw):
        session = {
            "session_key": self.key,
            "year": 2024,
            "circuit_short_name": "Testring",
            "country_name": "Nowhere",
            "date_start": START.isoformat(),
        }
        write_json(raw / "sessions" / f"{self.key}.json", [session])
        for endpoint, rows in self.rows.items():
            write_json(raw / endpoint / f"{self.key}.json", rows)


@pytest.fixture
def race():
    return Race()


@pytest.fixture
def undercuts(tmp_path):
    """Run every model on a race and return fct_undercuts as a list of dicts."""

    def run(race: Race) -> list[dict]:
        paths = Paths(tmp_path)
        race.write(paths.raw)
        with duckdb.connect() as con:
            con.execute("set timezone = 'UTC'")
            warehouse.load_raw(con, paths.raw)
            warehouse.run_models(con)
            warehouse.run_checks(con)
            return con.execute("select * from fct_undercuts").df().to_dict("records")

    return run
