import oracledb
import os
from dotenv import load_dotenv
from logging_setup import configure_logging
import structlog

load_dotenv()
log = structlog.get_logger()

DB_PASS = os.getenv("DB_PASS")

def test():
    conn = oracledb.connect(user="system", password=DB_PASS, dsn="localhost:1521/FREEPDB1")

    with conn.cursor() as cur:
        cur.execute("SELECT 'Połączono!' FROM dual")
        print(cur.fetchone()[0])

    conn.close()


def test2():
    with oracledb.connect(user="system", password=DB_PASS, dsn="localhost:1521/FREEPDB1") as connection:
        with connection.cursor() as cur:
            cur.execute("SELECT 'Połączonoooo!' FROM dual")
            log.info(f"{cur.fetchone()[0]}")
            connection.commit()


if __name__ == "__main__":
    configure_logging()
    test()
    test2()