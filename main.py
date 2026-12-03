import sys

import requests
from datetime import date, timedelta
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from logging_setup import configure_logging
import structlog

log = structlog.get_logger()

API = "https://api.nbp.pl/api/exchangerates/tables"
# https://api.nbp.pl/api/exchangerates/tables/{table}/{date}/


def create_session():
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def fetch_day(
    table: str, day: date, out_dir: Path = Path("data/bronze")
) -> Path | None:
    log.info("fetch_start", table=table, date=str(day))
    path = out_dir / f"nbp_{table.lower()}_{day}.json"
    if path.exists():  # idempotentnie: nie pobieraj drugi raz
        log.info("skip_exists", path=str(path))
        return path

    with create_session() as s:
        resp = s.get(f"{API}/{table}/{day}/", params={"format": "json"}, timeout=30)

    if resp.status_code == 404:  # brak publikacji tego dnia
        log.info("no_data", day=str(day))
        return None
    resp.raise_for_status()

    out_dir.mkdir(parents=True, exist_ok=True)
    path.write_bytes(resp.content)
    return path


def daterange(start: date, end: date):
    for n in range((end - start).days + 1):
        yield start + timedelta(days=n)


if __name__ == "__main__":
    configure_logging()
    end = date.today()
    start = end - timedelta(days=6)

    failed = []
    for day in daterange(start, end):
        try:
            fetch_day("A", day)
        except requests.exceptions.Timeout:
            log.error("Timeout error")
            failed.append(day)
        except requests.exceptions.ConnectionError:
            log.error("Connection error")
            failed.append(day)
        except requests.exceptions.HTTPError as e:
            log.error(f"HTTP error {e.response.status_code}")
            failed.append(day)
        except requests.exceptions.RequestException as e:
            log.error(f"Request error {e}")  # klasa bazowa, łapie wszystko powyżej
            failed.append(day)

    if failed:
        log.error("run_finished_with_errors", failed=[str(d) for d in failed])
        sys.exit(1)
