import oracledb
import os
from dotenv import load_dotenv

load_dotenv()

DB_PASS = os.getenv("DB_PASS")

conn = oracledb.connect(
    user="system", password="DB_PASS", dsn="localhost:1521/FREEPDB1"
)

with conn.cursor() as cur:
    cur.execute("SELECT 'Połączono!' FROM dual")
    print(cur.fetchone()[0])

conn.close()
