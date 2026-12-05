"""Testy ładowania do bronze (nbp.bronze) — kursor Oracle jest mockiem. Wygenerowane przez AI (Claude Code)."""

import hashlib
from datetime import date
from unittest.mock import MagicMock

import oracledb
import pytest

from nbp import bronze


def _conn(rowcount: int) -> tuple[MagicMock, MagicMock]:
    cur = MagicMock()
    cur.rowcount = rowcount
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cur
    return conn, cur


def test_upsert_passes_binds_and_sha():
    conn, cur = _conn(rowcount=1)
    raw = '[{"table":"A","rates":[{"code":"EUR","mid":4.25}]}]'

    bronze.upsert(conn, "a", date(2026, 1, 2), raw)

    cur.setinputsizes.assert_called_once_with(payload=oracledb.DB_TYPE_CLOB)
    cur.execute.assert_called_once_with(
        bronze.MERGE_SQL,
        table_type="A",  # znormalizowane do wielkiej litery
        request_date=date(2026, 1, 2),
        payload=raw,
        sha=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    )


def test_upsert_sha_handles_non_ascii():
    conn, cur = _conn(rowcount=1)
    raw = '{"currency":"złoty polski"}'

    bronze.upsert(conn, "A", date(2026, 1, 2), raw)

    sha = cur.execute.call_args.kwargs["sha"]
    assert sha == hashlib.sha256(raw.encode("utf-8")).hexdigest()
    assert len(sha) == 64  # mieści się w VARCHAR2(64)


@pytest.mark.parametrize(("rowcount", "expected"), [(1, True), (0, False)])
def test_upsert_reports_change(rowcount, expected):
    conn, _ = _conn(rowcount=rowcount)

    assert bronze.upsert(conn, "A", date(2026, 1, 2), "[]") is expected


def test_upsert_does_not_commit():
    conn, _ = _conn(rowcount=1)

    bronze.upsert(conn, "A", date(2026, 1, 2), "[]")

    conn.commit.assert_not_called()


def test_merge_only_updates_when_payload_changed():
    # Idempotencja: ponowne załadowanie tej samej treści nie zmienia wiersza.
    assert "WHERE t.payload_sha256 <> :sha" in bronze.MERGE_SQL
