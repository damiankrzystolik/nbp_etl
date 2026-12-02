import requests
from datetime import date, timedelta
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from logging_setup import configure_logging
import structlog

log = structlog.get_logger()

API = "https://api.nbp.pl/api/exchangerates/tables"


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


def fetch_table(
    table: str, start: date, end: date, out_dir: Path = Path("data/bronze")
) -> Path:
    log.info("fetch_start", table=table, start=str(start), end=str(end))
    with create_session() as s:
        resp = s.get(
            f"{API}/{table}/{start}/{end}/", params={"format": "json"}, timeout=30
        )
        resp.raise_for_status()
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"nbp_a_{start}_{end}.json"
        path.write_text(resp.text, encoding="utf-8")  # bez parsowania i zmian
        log.info("fetch_done", table=table, path=str(path), bytes=len(resp.content))
        return path


if __name__ == "__main__":
    configure_logging()

    end = date.today()
    start = end - timedelta(days=6)

    try:
        path = fetch_table("A", start, end)
    except requests.exceptions.Timeout:
        log.error("Timeout error")
    except requests.exceptions.ConnectionError:
        log.error("Connection error")
    except requests.exceptions.HTTPError as e:
        log.error(f"HTTP error {e.response.status_code}")
    except requests.exceptions.RequestException as e:
        log.error(f"Request error {e}")  # klasa bazowa, łapie wszystko powyżej
