"""Orkiestracja: pobierz dni z API i załaduj surowy JSON do bronze."""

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


def daterange(start: date, end: date):
    for n in range((end - start).days + 1):
        yield start + timedelta(days=n)


def main() -> int:
    configure_logging()
    end = date.today()
    start = end - timedelta(days=6)

    failed: list[date] = []
    with connect() as conn, create_session() as session:
        for day in daterange(start, end):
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
    sys.exit(main())
