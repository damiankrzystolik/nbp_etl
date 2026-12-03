"""Extract: tylko HTTP do API NBP. Nie zna bazy ani plików."""

from datetime import date

import requests
import structlog
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = structlog.get_logger()

API = "https://api.nbp.pl/api/exchangerates/tables"
# https://api.nbp.pl/api/exchangerates/tables/{table}/{date}/


def create_session() -> requests.Session:
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    s = requests.Session()
    s.mount("https://", HTTPAdapter(max_retries=retry))
    return s


def fetch_day(session: requests.Session, table: str, day: date) -> str | None:
    """Zwraca surowy JSON (tekst, bez parsowania) albo None, gdy brak publikacji."""
    log.info("fetch_start", table=table, date=str(day))
    resp = session.get(f"{API}/{table}/{day}/", params={"format": "json"}, timeout=30)

    if resp.status_code == 404:  # weekend / święto: NBP nie publikuje tabeli
        log.info("no_data", table=table, date=str(day))
        return None
    resp.raise_for_status()
    return resp.text
