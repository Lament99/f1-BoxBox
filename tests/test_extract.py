from datetime import UTC, datetime

import httpx
import pytest

from boxbox.client import OpenF1Client, OpenF1Error
from boxbox.config import ENDPOINTS
from boxbox.extract import extract_race, finished_races


class Clock:
    """Time that only moves when someone sleeps."""

    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def __call__(self):
        return self.now


def make_client(handler, clock=None):
    clock = clock or Clock()
    return OpenF1Client(transport=httpx.MockTransport(handler), sleep=clock.sleep, clock=clock)


def test_requests_are_paced():
    clock = Clock()
    client = make_client(lambda r: httpx.Response(200, json=[]), clock)
    for _ in range(3):
        client.get("laps")
    assert clock.sleeps == pytest.approx([2.1, 2.1])


def test_rate_limit_is_retried():
    answers = iter([httpx.Response(429), httpx.Response(200, json=[{"ok": 1}])])
    assert make_client(lambda r: next(answers)).get("laps") == [{"ok": 1}]


def test_gives_up_with_a_clear_error():
    with pytest.raises(OpenF1Error, match="laps.*HTTP 503"):
        make_client(lambda r: httpx.Response(503)).get("laps", session_key=1)


def test_bad_request_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(422)

    with pytest.raises(OpenF1Error):
        make_client(handler).get("laps")
    assert len(calls) == 1


def test_404_means_no_rows():
    assert make_client(lambda r: httpx.Response(404)).get("pit") == []


def test_only_finished_races_are_listed():
    def session(key, end, cancelled=False):
        return {"session_key": key, "date_end": end, "is_cancelled": cancelled}

    rows = [
        session(1, "2024-03-02T17:00:00+00:00"),
        session(2, "2024-03-09T19:00:00+00:00", cancelled=True),
        session(3, "2024-03-24T06:00:00+00:00"),  # ended an hour before "now"
    ]
    client = make_client(lambda r: httpx.Response(200, json=rows))
    now = datetime(2024, 3, 24, 7, tzinfo=UTC)
    assert [r["session_key"] for r in finished_races(client, [2024], now)] == [1]


def test_race_is_fetched_once_and_empty_answers_are_asked_again(tmp_path):
    asked = []

    def handler(request):
        endpoint = request.url.path.rsplit("/", 1)[-1]
        asked.append(endpoint)
        return httpx.Response(200, json=[] if endpoint == "pit" else [{"x": 1}])

    client = make_client(handler)
    race = {"session_key": 7}
    assert extract_race(client, tmp_path, race) == len(ENDPOINTS)
    asked.clear()
    extract_race(client, tmp_path, race)
    assert asked == ["pit"]
