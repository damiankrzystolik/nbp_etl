# nbp_etl

ETL kursów walut z API NBP do Oracle. Na razie warstwa **bronze**: surowy JSON
tabeli kursów (tabela A) trafia bez zmian do bazy.

```
API NBP  ->  nbp/api.py  ->  nbp/bronze.py  ->  Oracle: nbp_bronze_raw
 (HTTP)      (extract)        (load, MERGE)       (CLOB + IS JSON)
```

## Wymagania

- Python 3.12+ i [uv](https://docs.astral.sh/uv/)
- Oracle Database 23ai (np. Oracle Free w Dockerze, PDB `FREEPDB1`).
  DDL używa `CREATE TABLE IF NOT EXISTS`, które jest dostępne od 23ai.

## Struktura

```
nbp_etl/
  admin/
    create_user_example.sql  # wzór skryptu tworzącego użytkownika (uruchamiany jako SYSTEM)
    create_user.sql          # Twoja kopia z prawdziwym hasłem, w .gitignore
  sql/
    001_bronze.sql           # DDL tabeli nbp_bronze_raw
  nbp/
    api.py                   # create_session(), fetch_day(): tylko HTTP, zwraca surowy tekst
    bronze.py                # upsert(): MERGE do bronze
    db.py                    # connect(), apply_sql_file()
    logging_setup.py         # konfiguracja structlog
  init_db.py                 # wykonuje pliki z sql/ po kolei
  main.py                    # orkiestracja: fetch -> upsert -> commit, dzień po dniu
  .env.example               # wzór konfiguracji połączenia
```

Zasada podziału: `api.py` nie zna bazy, `bronze.py` nie zna HTTP, a `main.py` je łączy.

## Konfiguracja

### 1. Użytkownik aplikacji (jednorazowo, jako SYSTEM)

Aplikacja nie powinna łączyć się jako `system`. Użytkownika tworzysz ręcznie,
np. w konsoli DB Browser w PyCharmie, połączonej jako `system` z PDB.

1. Upewnij się, że jesteś w PDB, a nie w `CDB$ROOT`:
   ```sql
   SELECT SYS_CONTEXT('USERENV', 'CON_NAME') FROM dual;  -- FREEPDB1
   -- jeśli nie: ALTER SESSION SET CONTAINER = FREEPDB1;
   ```
2. Skopiuj `admin/create_user_example.sql` do `admin/create_user.sql`, wpisz własne
   hasło i wykonaj skrypt. Plik `admin/create_user.sql` jest w `.gitignore`.
   Użytkownik dostaje `CREATE SESSION/TABLE/VIEW/SEQUENCE/PROCEDURE` oraz
   `QUOTA UNLIMITED ON users`.

Skryptu tworzącego użytkownika **nie** wkładaj do `sql/`: `init_db.py` wykonuje
tamte pliki jako `nbp_app`, który nie ma prawa tworzyć użytkowników (ORA-01031).

### 2. Zmienne środowiskowe

```bash
cp .env.example .env
```

```
DB_USER=nbp_app
DB_PASS=<hasło z create_user.sql>
DB_DSN=localhost:1521/FREEPDB1
```

Bez spacji wokół `=`. Hasło ze znakiem `#` ujmij w cudzysłowy, bo reszta linii
zostanie uznana za komentarz. `.env` jest w `.gitignore`.

### 3. Zależności i tabele

```bash
uv sync
uv run python init_db.py   # tworzy nbp_bronze_raw (bezpieczne do powtórzenia)
```

## Uruchomienie

```bash
uv run python main.py
```

Pobiera tabelę A z ostatnich 7 dni (łącznie z dziś), po jednym zapytaniu na dzień,
i ładuje każdy dzień do bazy z osobnym `commit`.

- **Dni bez publikacji** (weekendy, święta): API zwraca 404. To normalna sytuacja,
  dzień jest pomijany (`no_data` w logu).
- **Błąd jednego dnia** (HTTP lub baza) nie przerywa reszty. Na końcu skrypt
  kończy się kodem `1` i wypisuje listę nieudanych dni.
- **Ponowne uruchomienie jest bezpieczne.** `MERGE` po `(table_type, request_date)`
  wstawia nowy dzień, a istniejący aktualizuje tylko wtedy, gdy zmienił się
  hash SHA-256 treści (NBP czasem koryguje tabele). Dla niezmienionych dni
  `changed=False`.

## Tabela `nbp_bronze_raw`

| Kolumna          | Opis                                             |
|------------------|--------------------------------------------------|
| `id`             | klucz główny (identity)                          |
| `table_type`     | typ tabeli NBP, np. `A`                          |
| `request_date`   | dzień, o który pytano API                        |
| `payload`        | surowy JSON (`CLOB`, ograniczenie `IS JSON`)     |
| `payload_sha256` | hash treści, wykrywa korekty                     |
| `loaded_at`      | czas załadowania lub ostatniej zmiany            |

Unikalność: `(table_type, request_date)`. `CLOB` zachowuje tekst bajt w bajt,
dlatego nie użyto natywnego typu `JSON`, który normalizuje dokument.

Podgląd własnych tabel (jako `nbp_app`):

```sql
SELECT table_name FROM user_tables;
```

Jako `system` (przez DB Browser):

```sql
SELECT owner, table_name FROM dba_tables WHERE owner = 'NBP_APP';
```

## Rozwiązywanie problemów

| Błąd | Przyczyna i rozwiązanie |
|------|-------------------------|
| `ORA-01017: invalid credential` | Hasło w `.env` różni się od tego w bazie albo konto jest zablokowane. Sprawdź `SELECT username, account_status FROM dba_users WHERE username = 'NBP_APP'`, w razie potrzeby `ALTER USER nbp_app IDENTIFIED BY "..."` w PDB. Pomaga też test logowania osobnym połączeniem w DB Browser. |
| `ORA-01950: insufficient quota on tablespace USERS` | Brak przydziału miejsca: `ALTER USER nbp_app QUOTA UNLIMITED ON users;` jako `system`. Nazwę tablespace sprawdzisz w `dba_tablespaces`. |
| `ORA-01031: insufficient privileges` przy `init_db.py` | Brakuje grantów dla `nbp_app` (patrz `admin/create_user_example.sql`). |
| `KeyError: 'DB_USER'` | Brak `.env` lub zmiennej w nim. |

Pomyłkowo utworzonego użytkownika usuniesz jako `system`: `DROP USER nazwa CASCADE;`.

## Lint

```bash
uv run ruff check .
uv run ruff format --check .
```

## Plan

- Warstwa **silver**: parsowanie JSON do tabel `nbp_rate_table` i `nbp_rate`
  (nagłówek + kursy), `sql/002_silver.sql` i `nbp/silver.py`.
