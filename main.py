"""Orkiestracja: pobierz dni z API i załaduj surowy JSON do bronze."""

import argparse
import sys
from datetime import date, timedelta

import oracledb
import requests
import structlog

from nbp import bronze
from nbp.api import create_session, fetch_day
from nbp.db import connect
from nbp.logging_setup import configure_logging

log = structlog.get_logger()

TABLE = "A"


def positive_int(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("musi być liczbą >= 1")
    return n


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pobiera kursy NBP i zapisuje je w bronze."
    )
    parser.add_argument(
        "--days",
        type=positive_int,
        default=7,
        help="ile dni pobrać, łącznie z dzisiejszym (domyślnie 7)",
    )
    return parser.parse_args()


def main(days: int) -> int:
    configure_logging()
    today = date.today()
    # dzisiaj i days-1 dni wstecz (łącznie `days` dni), od najstarszego
    dates = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]

    failed: list[date] = []
    with connect() as conn, create_session() as session:
        for day in dates:
            try:
                raw = fetch_day(session, TABLE, day)
                if raw is None:
                    continue
                bronze.upsert(conn, TABLE, day, raw)
                conn.commit()
            except requests.exceptions.RequestException:
                log.exception("fetch_failed", date=str(day))
                failed.append(day)
            except oracledb.Error:
                log.exception("db_failed", date=str(day))
                conn.rollback()
                failed.append(day)

    if failed:
        log.error("run_finished_with_errors", failed=[str(d) for d in failed])
        return 1
    return 0


if __name__ == "__main__":
    args = parse_args()
    sys.exit(main(args.days))
