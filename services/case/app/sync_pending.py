"""Retry knowledge syncs the resolve request could not complete (SCRUM-78).

    docker compose run --rm case python -m app.sync_pending
    docker compose run --rm case python -m app.sync_pending --backfill

Safe to rerun: a row that no longer describes its case is superseded rather than
published, and a row that fails stays pending for the next run. Nothing here changes a
case's status, so a knowledge base that cannot be reached never un-resolves a case.
"""

import argparse
import logging
import sys

from psycopg import Error

from .sync import enqueue_backfill, process_pending


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Process pending knowledge syncs.")
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="First queue every resolved case that has a confirmed resolution, then process the queue.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "With --backfill, queue every resolved case even when this service already "
            "recorded it as synced. For rebuilding a knowledge base that lost documents."
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Most rows to process in this run (default: 100).",
    )
    arguments = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        if arguments.backfill:
            queued = enqueue_backfill(force=arguments.force)
            print(f"Backfill queued {queued} case(s).")
        outcome = process_pending(limit=arguments.limit)
    except Error as error:
        print(f"Could not reach the case database: {error}", file=sys.stderr)
        return 1

    print(f"Processed {outcome}.")
    # Rows left pending are expected when the Knowledge service is down, and the next
    # run picks them up, so they are not a failure of this command.
    return 0


if __name__ == "__main__":
    sys.exit(main())
