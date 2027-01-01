"""The pipeline as a Prefect flow: extract, load, model, check, export."""

from datetime import UTC, datetime

from prefect import flow, get_run_logger, task
from prefect.cache_policies import NO_CACHE

from boxbox import warehouse
from boxbox.client import OpenF1Client
from boxbox.config import FIRST_SEASON, Paths
from boxbox.extract import extract_race, finished_races, missing_endpoints


@task(cache_policy=NO_CACHE)
def list_races(client: OpenF1Client, seasons: list[int]) -> list[dict]:
    return finished_races(client, seasons)


@task(task_run_name="extract-{label}", retries=2, retry_delay_seconds=60, cache_policy=NO_CACHE)
def extract(client: OpenF1Client, paths: Paths, race: dict, label: str) -> int:
    return extract_race(client, paths.raw, race)


@task(cache_policy=NO_CACHE)
def build(paths: Paths) -> dict[str, int]:
    """Rebuild from raw every time. It takes seconds, and there is no state to drift."""
    with warehouse.connect(paths) as con:
        counts = warehouse.load_raw(con, paths.raw)
        warehouse.run_models(con)
    return counts


@task(cache_policy=NO_CACHE)
def check(paths: Paths) -> list[str]:
    with warehouse.connect(paths) as con:
        return warehouse.run_checks(con)


@task(cache_policy=NO_CACHE)
def export(paths: Paths) -> list[str]:
    with warehouse.connect(paths) as con:
        files = warehouse.export_marts(con, paths.marts)
        files.append(warehouse.export_site(con, paths.site_data))
        return [str(f) for f in files]


@flow(name="boxbox", log_prints=True)
def pipeline(seasons: list[int] | None = None, offline: bool = False) -> None:
    """Fetch new races, rebuild the warehouse, and publish only if every check passes.

    offline skips the API and rebuilds from the files already in data/raw.
    """
    log = get_run_logger()
    paths = Paths.default()
    if not offline:
        seasons = seasons or list(range(FIRST_SEASON, datetime.now(UTC).year + 1))
        with OpenF1Client() as client:
            races = list_races(client, seasons)
            new = [r for r in races if missing_endpoints(paths.raw, r["session_key"])]
            log.info("%d races finished, %d to fetch", len(races), len(new))
            for race in new:
                label = f"{race['year']}-{race['circuit_short_name']}"
                extract(client, paths, race, label)
    log.info("Loaded %s", build(paths))
    log.info("Passed checks: %s", ", ".join(check(paths)))
    log.info("Exported %s", ", ".join(export(paths)))
