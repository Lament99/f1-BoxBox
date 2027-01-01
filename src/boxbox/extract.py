"""Download race data to data/raw, one JSON file per endpoint and session.

A finished race never changes, so a file on disk is never requested again.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from boxbox.client import OpenF1Client
from boxbox.config import ENDPOINTS

# OpenF1 treats a session as live until 30 minutes after it ends.
SETTLE_TIME = timedelta(hours=2)


def finished_races(client: OpenF1Client, seasons: list[int], now: datetime | None = None):
    """Grands Prix that have been run. Sprints have no real pit stops and are left out."""
    now = now or datetime.now(UTC)
    races = []
    for season in seasons:
        for session in client.get("sessions", year=season, session_name="Race"):
            ended = datetime.fromisoformat(session["date_end"]) + SETTLE_TIME < now
            if ended and not session.get("is_cancelled"):
                races.append(session)
    return races


def missing_endpoints(raw: Path, session_key: int) -> list[str]:
    return [e for e in ENDPOINTS if not (raw / e / f"{session_key}.json").exists()]


def extract_race(client: OpenF1Client, raw: Path, race: dict) -> int:
    """Fetch whatever is missing for one race. Returns the number of requests made."""
    key = race["session_key"]
    missing = missing_endpoints(raw, key)
    for endpoint in missing:
        rows = client.get(endpoint, session_key=key)
        # An empty answer may just mean "not published yet", so it is not cached.
        if rows:
            write_json(raw / endpoint / f"{key}.json", rows)
    write_json(raw / "sessions" / f"{key}.json", [race])
    return len(missing)


def write_json(path: Path, rows: list[dict]) -> None:
    """Write via a temporary file so an interrupted run never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows), encoding="utf-8")
    tmp.replace(path)
