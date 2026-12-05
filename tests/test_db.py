"""Testy nbp.db — połączenie i wykonywanie plików .sql bez bazy. Wygenerowane przez AI (Claude Code)."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from nbp import db

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def _conn() -> tuple[MagicMock, MagicMock]:
    cur = MagicMock()
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    return conn, cur


def test_connect_uses_env(monkeypatch):
    monkeypatch.setenv("DB_USER", "nbp_app")
    monkeypatch.setenv("DB_PASS", "secret")
    monkeypatch.setenv("DB_DSN", "localhost/FREEPDB1")
    fake_connect = MagicMock()
    monkeypatch.setattr(db.oracledb, "connect", fake_connect)

    db.connect()

    fake_connect.assert_called_once_with(
        user="nbp_app", password="secret", dsn="localhost/FREEPDB1"
    )


def test_connect_fails_without_env(monkeypatch):
    monkeypatch.delenv("DB_USER", raising=False)

    with pytest.raises(KeyError):
        db.connect()


def test_apply_sql_file_splits_and_skips_empty(tmp_path):
    path = tmp_path / "x.sql"
    path.write_text("CREATE TABLE a (x NUMBER);\n\n  ;\nCREATE TABLE b (y NUMBER);\n")
    conn, cur = _conn()

    db.apply_sql_file(conn, path)

    assert [c.args[0] for c in cur.execute.call_args_list] == [
        "CREATE TABLE a (x NUMBER)",
        "CREATE TABLE b (y NUMBER)",
    ]


@pytest.mark.parametrize("path", sorted(SQL_DIR.glob("*.sql")), ids=lambda p: p.name)
def test_project_sql_files_are_split_into_statements(path):
    conn, cur = _conn()

    db.apply_sql_file(conn, path)

    statements = [c.args[0] for c in cur.execute.call_args_list]
    assert statements, "plik nie zawiera żadnej instrukcji"
    assert all(not s.endswith(";") for s in statements)
