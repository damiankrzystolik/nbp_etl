"""Tworzy tabele: uruchamia po kolei pliki z katalogu sql/."""

from pathlib import Path

from nbp.db import apply_sql_file, connect
from nbp.logging_setup import configure_logging

if __name__ == "__main__":
    configure_logging()
    with connect() as conn:
        for path in sorted(Path("sql").glob("*.sql")):
            apply_sql_file(conn, path)
