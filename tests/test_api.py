"""Testy warstwy extract (nbp.api) — bez prawdziwego HTTP. Wygenerowane przez AI (Claude Code)."""

from datetime import date
from unittest.mock import MagicMock

import pytest
import requests

from nbp import api


def _response(status: int, text: str = "") -> requests.Response:
    resp = requests.Response()
    resp.status_code = status
    resp._content = text.encode("utf-8")
    resp.encoding = "utf-8"
    resp.url = "https://api.nbp.pl/test"
    return resp


def _session(resp: requests.Response) -> MagicMock:
    session = MagicMock(spec=requests.Session)
    session.get.return_value = resp
    return session


def test_fetch_day_returns_raw_text():
    raw = '[{"table":"A","no":"001/A/NBP/2026","rates":[]}]'
    session = _session(_response(200, raw))

    assert api.fetch_day(session, "A", date(2026, 1, 2)) == raw


def test_fetch_day_builds_url_and_params():
    session = _session(_response(200, "[]"))

    api.fetch_day(session, "A", date(2026, 1, 2))

    session.get.assert_called_once_with(
        "https://api.nbp.pl/api/exchangerates/tables/A/2026-01-02/",
        params={"format": "json"},
        timeout=30,
    )


def test_fetch_day_404_means_no_publication():
    session = _session(_response(404, "404 NotFound - Not Found - Brak danych"))

    assert api.fetch_day(session, "A", date(2026, 1, 3)) is None


@pytest.mark.parametrize("status", [400, 500, 503])
def test_fetch_day_raises_on_http_error(status):
    session = _session(_response(status))

    with pytest.raises(requests.exceptions.HTTPError):
        api.fetch_day(session, "A", date(2026, 1, 2))


def test_create_session_has_retry_on_https():
    session = api.create_session()
    retry = session.get_adapter("https://api.nbp.pl").max_retries

    assert retry.total == 3
    assert retry.backoff_factor == 1
    assert set(retry.status_forcelist) == {429, 500, 502, 503, 504}
    assert "GET" in retry.allowed_methods
