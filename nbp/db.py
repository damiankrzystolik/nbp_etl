"""Połączenie z Oracle i uruchamianie skryptów DDL. Nic więcej."""

import os
from pathlib import Path

import oracledb
import structlog
from dotenv import load_dotenv

load_dotenv()
log = structlog.get_logger()


def connect() -> oracledb.Connection:
    return oracledb.connect(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASS"],
        dsn=os.environ["DB_DSN"],
    )


def apply_sql_file(conn: oracledb.Connection, path: Path) -> None:
    """Wykonuje instrukcje z pliku .sql rozdzielone średnikiem (tylko prosty DDL)."""
    statements = [s.strip() for s in path.read_text(encoding="utf-8").split(";")]
    with conn.cursor() as cur:
        for stmt in filter(None, statements):
            cur.execute(stmt)
    log.info("sql_applied", file=path.name)
