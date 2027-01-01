"""Small OpenF1 client: paced requests, retries, and a clear error when it gives up."""

import time
from collections.abc import Callable

import httpx

from boxbox.config import API_URL, MIN_REQUEST_INTERVAL_S

RETRY_STATUS = {429, 500, 502, 503, 504}


class OpenF1Error(RuntimeError):
    pass


class OpenF1Client:
    def __init__(
        self,
        min_interval: float = MIN_REQUEST_INTERVAL_S,
        max_attempts: int = 5,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._http = httpx.Client(base_url=API_URL, timeout=60, transport=transport)
        self._min_interval = min_interval
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None

    def __enter__(self) -> "OpenF1Client":
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    def get(self, endpoint: str, **params: object) -> list[dict]:
        error = ""
        for attempt in range(1, self._max_attempts + 1):
            self._pace()
            try:
                response = self._http.get(f"/{endpoint}", params=params)
            except httpx.TransportError as exc:
                error = repr(exc)
            else:
                if response.status_code == 200:
                    return response.json()
                if response.status_code == 404:  # OpenF1's way of saying "no rows"
                    return []
                error = f"HTTP {response.status_code}"
                if response.status_code not in RETRY_STATUS:
                    break
            if attempt < self._max_attempts:
                self._sleep(5 * 2 ** (attempt - 1))
        raise OpenF1Error(f"{endpoint} {params}: {error}")

    def _pace(self) -> None:
        if self._last_request is not None:
            wait = self._min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = self._clock()
