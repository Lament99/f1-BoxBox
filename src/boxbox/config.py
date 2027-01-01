"""Paths and settings. Everything hangs off BOXBOX_HOME (default: the repo root)."""

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = REPO_ROOT / "sql"

API_URL = "https://api.openf1.org/v1"
FIRST_SEASON = 2023  # OpenF1 has no earlier data

# Free tier: 3 requests a second and 30 a minute. One every 2.1 s respects both.
MIN_REQUEST_INTERVAL_S = 2.1

ENDPOINTS = ("drivers", "laps", "pit", "race_control", "stints")


@dataclass(frozen=True)
class Paths:
    home: Path

    @classmethod
    def default(cls) -> "Paths":
        return cls(Path(os.environ.get("BOXBOX_HOME", REPO_ROOT)))

    @property
    def raw(self) -> Path:
        return self.home / "data" / "raw"

    @property
    def warehouse(self) -> Path:
        return self.home / "data" / "boxbox.duckdb"

    @property
    def marts(self) -> Path:
        return self.home / "data" / "marts"

    @property
    def site_data(self) -> Path:
        return self.home / "site" / "data.json"
