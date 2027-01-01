"""Load raw JSON into DuckDB, run the SQL models in file order, check them, export them."""

import json
from pathlib import Path

import duckdb

from boxbox.config import SQL_DIR, Paths

# Declared rather than inferred, so a race with an all-null column cannot change a type.
RAW_COLUMNS = {
    "sessions": {
        "session_key": "INTEGER",
        "year": "INTEGER",
        "circuit_short_name": "VARCHAR",
        "country_name": "VARCHAR",
        "date_start": "TIMESTAMPTZ",
    },
    "drivers": {
        "session_key": "INTEGER",
        "driver_number": "INTEGER",
        "name_acronym": "VARCHAR",
        "team_name": "VARCHAR",
    },
    "laps": {
        "session_key": "INTEGER",
        "driver_number": "INTEGER",
        "lap_number": "INTEGER",
        "date_start": "TIMESTAMPTZ",
        "lap_duration": "DOUBLE",
    },
    "pit": {
        "session_key": "INTEGER",
        "driver_number": "INTEGER",
        "lap_number": "INTEGER",
        "lane_duration": "DOUBLE",
    },
    "race_control": {
        "session_key": "INTEGER",
        "date": "TIMESTAMPTZ",
        "category": "VARCHAR",
        "flag": "VARCHAR",
        "message": "VARCHAR",
    },
    "stints": {
        "session_key": "INTEGER",
        "driver_number": "INTEGER",
        "stint_number": "INTEGER",
        "lap_start": "INTEGER",
        "lap_end": "INTEGER",
        "compound": "VARCHAR",
        "tyre_age_at_start": "INTEGER",
    },
}

EXPORTS = ("fct_undercuts", "stg_races")


class DataCheckError(RuntimeError):
    pass


def connect(paths: Paths) -> duckdb.DuckDBPyConnection:
    paths.warehouse.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(paths.warehouse))
    con.execute("set timezone = 'UTC'")
    return con


def load_raw(con: duckdb.DuckDBPyConnection, raw: Path) -> dict[str, int]:
    con.execute("create schema if not exists raw")
    counts = {}
    for table, columns in RAW_COLUMNS.items():
        pattern = (raw / table / "*.json").as_posix()
        con.execute(
            f"create or replace table raw.{table} as "
            f"select * from read_json(?, columns = {columns}, format = 'array')",
            [pattern],
        )
        counts[table] = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
    return counts


def run_models(con: duckdb.DuckDBPyConnection) -> list[str]:
    files = sorted((SQL_DIR / "staging").glob("*.sql")) + sorted((SQL_DIR / "marts").glob("*.sql"))
    for file in files:
        con.execute(file.read_text(encoding="utf-8"))
    return [f.stem for f in files]


def run_checks(con: duckdb.DuckDBPyConnection) -> list[str]:
    """Each file in sql/checks selects rows that should not exist. Any row is a failure."""
    files = sorted((SQL_DIR / "checks").glob("*.sql"))
    failures = []
    for file in files:
        bad = con.execute(file.read_text(encoding="utf-8")).fetchall()
        if bad:
            failures.append(f"{file.stem}: {len(bad)} rows, e.g. {bad[0]}")
    if failures:
        raise DataCheckError("Data checks failed\n" + "\n".join(failures))
    return [f.stem for f in files]


def export_marts(con: duckdb.DuckDBPyConnection, marts: Path) -> list[Path]:
    """Write the finished tables as Parquet, for anyone who wants to analyse them."""
    marts.mkdir(parents=True, exist_ok=True)
    out = []
    for table in EXPORTS:
        path = marts / f"{table}.parquet"
        con.execute(f"copy {table} to '{path.as_posix()}' (format parquet)")
        out.append(path)
    return out


def export_site(con: duckdb.DuckDBPyConnection, path: Path) -> Path:
    """Write the one file the web page reads."""

    def rows(sql: str) -> list[dict]:
        cursor = con.execute(sql)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    data = {
        "races": rows("""
            select season, circuit, is_complete as complete
            from stg_races order by season, race_number
        """),
        "left_out": rows("""
            select excluded_because as reason, count(*) as attempts
            from fct_undercuts where excluded_because is not null
            group by all order by attempts desc, reason
        """),
        "attempts": rows("""
            select season, circuit, attacker_lap as lap, attacker, defender,
                gap_before_s::double as gap, gained_s::double as gained,
                response_laps as reply, attacker_position as position,
                gained_in_pits_s::double as in_pits, worked
            from fct_undercuts where excluded_because is null
            order by season desc, race_number desc, attacker_lap desc, attacker
        """),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8", newline="\n")
    return path
