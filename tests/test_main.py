"""Testy orkiestracji (main.py) — API i baza zastąpione atrapami. Wygenerowane przez AI (Claude Code)."""

import argparse
from datetime import date, timedelta
from unittest.mock import MagicMock

import oracledb
import pytest
import requests

import main

TODAY = date(2026, 1, 7)


class FakeDate(date):
    @classmethod
    def today(cls):
        return TODAY


@pytest.fixture
def env(monkeypatch):
    """Podmienia połączenie, sesję HTTP, fetch i upsert; zwraca atrapy."""
    conn = MagicMock()
    conn.__enter__.return_value = conn
    session = MagicMock()
    session.__enter__.return_value = session

    fetch = MagicMock(side_effect=lambda s, t, d: f'["{d}"]')
    upsert = MagicMock(return_value=True)

    monkeypatch.setattr(main, "date", FakeDate)
    monkeypatch.setattr(main, "configure_logging", lambda: None)
    monkeypatch.setattr(main, "connect", lambda: conn)
    monkeypatch.setattr(main, "create_session", lambda: session)
    monkeypatch.setattr(main, "fetch_day", fetch)
    monkeypatch.setattr(main.bronze, "upsert", upsert)
    return argparse.Namespace(conn=conn, session=session, fetch=fetch, upsert=upsert)


# --- positive_int / parse_args -------------------------------------------


@pytest.mark.parametrize("value", ["1", "7", "365"])
def test_positive_int_accepts(value):
    assert main.positive_int(value) == int(value)


@pytest.mark.parametrize("value", ["0", "-3"])
def test_positive_int_rejects_non_positive(value):
    with pytest.raises(argparse.ArgumentTypeError):
        main.positive_int(value)


def test_positive_int_rejects_non_number():
    with pytest.raises(ValueError):
        main.positive_int("abc")


def test_parse_args_default(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py"])
    assert main.parse_args().days == 7


def test_parse_args_days(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "--days", "30"])
    assert main.parse_args().days == 30


def test_parse_args_rejects_zero(monkeypatch):
    monkeypatch.setattr("sys.argv", ["main.py", "--days", "0"])
    with pytest.raises(SystemExit):
        main.parse_args()


# --- main ----------------------------------------------------------------


def test_main_fetches_days_oldest_first_including_today(env):
    assert main.main(3) == 0

    days = [c.args[2] for c in env.fetch.call_args_list]
    assert days == [TODAY - timedelta(days=2), TODAY - timedelta(days=1), TODAY]
    assert all(c.args[0] is env.session for c in env.fetch.call_args_list)
    assert all(c.args[1] == "A" for c in env.fetch.call_args_list)


def test_main_single_day_is_today(env):
    main.main(1)

    env.fetch.assert_called_once_with(env.session, "A", TODAY)


def test_main_loads_and_commits_each_day(env):
    assert main.main(2) == 0

    env.upsert.assert_any_call(env.conn, "A", TODAY, f'["{TODAY}"]')
    assert env.upsert.call_count == 2
    assert env.conn.commit.call_count == 2


def test_main_skips_days_without_publication(env):
    env.fetch.side_effect = lambda s, t, d: None if d == TODAY else "[]"

    assert main.main(2) == 0

    env.upsert.assert_called_once()
    assert env.upsert.call_args.args[2] == TODAY - timedelta(days=1)


def test_main_http_error_continues_and_returns_1(env):
    def fetch(s, t, d):
        if d == TODAY - timedelta(days=1):
            raise requests.exceptions.ConnectionError("down")
        return "[]"

    env.fetch.side_effect = fetch

    assert main.main(3) == 1

    # pozostałe dni nadal załadowane
    assert env.upsert.call_count == 2
    assert env.conn.commit.call_count == 2
    env.conn.rollback.assert_not_called()


def test_main_db_error_rolls_back_and_continues(env):
    calls = {"n": 0}

    def upsert(conn, table, day, raw):
        calls["n"] += 1
        if calls["n"] == 1:
            raise oracledb.DatabaseError("ORA-02290: check constraint violated")
        return True

    env.upsert.side_effect = upsert

    assert main.main(2) == 1

    env.conn.rollback.assert_called_once()
    assert env.conn.commit.call_count == 1


def test_main_unexpected_error_propagates(env):
    env.upsert.side_effect = RuntimeError("bug")

    with pytest.raises(RuntimeError):
        main.main(1)
