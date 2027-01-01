"""boxbox run | boxbox schedule"""

import argparse
import os


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="boxbox", description="F1 pit stop analytics pipeline")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run the pipeline once")
    run.add_argument("--season", type=int, action="append", help="repeatable; default: all")
    run.add_argument("--offline", action="store_true", help="rebuild from data/raw only")

    schedule = commands.add_parser(
        "schedule", help="refresh on a schedule (needs `prefect server start`)"
    )
    schedule.add_argument("--cron", default="0 6 * * 1", help="default: Mondays at 06:00 UTC")

    args = parser.parse_args(argv)

    # Usage reporting is off: it is not needed, and it can lock a brand-new Prefect database.
    os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")
    from boxbox.flow import pipeline  # imported late: Prefect is slow to load

    if args.command == "run":
        pipeline(seasons=args.season, offline=args.offline)
    else:
        pipeline.serve(name="weekly", cron=args.cron)


if __name__ == "__main__":
    main()
