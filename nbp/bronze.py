"""Load do warstwy bronze: surowy JSON z API do tabeli nbp_bronze_raw."""

import hashlib
from datetime import date

import oracledb
import structlog

log = structlog.get_logger()

MERGE_SQL = """
MERGE INTO nbp_bronze_raw t
USING (SELECT :table_type AS table_type, :request_date AS request_date FROM dual) s
ON (t.table_type = s.table_type AND t.request_date = s.request_date)
WHEN MATCHED THEN UPDATE
    SET t.payload = :payload, t.payload_sha256 = :sha, t.loaded_at = SYSTIMESTAMP
    WHERE t.payload_sha256 <> :sha
WHEN NOT MATCHED THEN INSERT (table_type, request_date, payload, payload_sha256)
    VALUES (s.table_type, s.request_date, :payload, :sha)
"""


def upsert(conn: oracledb.Connection, table: str, day: date, raw: str) -> bool:
    """Wstawia dzień albo aktualizuje, jeśli treść się zmieniła. Nie robi commit.

    Zwraca True, gdy wiersz został wstawiony lub zmieniony, False gdy bez zmian.
    """
    sha = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    with conn.cursor() as cur:
        cur.setinputsizes(payload=oracledb.DB_TYPE_CLOB)
        cur.execute(
            MERGE_SQL,
            table_type=table.upper(),
            request_date=day,
            payload=raw,
            sha=sha,
        )
        changed = cur.rowcount > 0
    log.info("bronze_upsert", table=table, date=str(day), changed=changed)
    return changed
