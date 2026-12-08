# ELT z API NBP

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Oracle](https://img.shields.io/badge/Oracle-23ai-F80000?logo=oracle&logoColor=white)
![uv](https://img.shields.io/badge/uv-package%20manager-DE5FE9)
![ruff](https://img.shields.io/badge/lint-ruff-D7FF64)

Pipeline **ELT**, który pobiera kursy walut z [API Narodowego Banku Polskiego](https://api.nbp.pl/)
i ładuje je do Oracle według **architektury medalionowej**: dane przechodzą przez
kolejne warstwy, od surowych (bronze), przez oczyszczone (silver), do gotowych
do analizy (gold).

Dlaczego ELT, a nie ETL: dane trafiają do bazy **bez żadnej transformacji**, w takiej
postaci, w jakiej zwróciło je API. Transformacje (parsowanie JSON, model wymiarowy)
dzieją się dopiero w bazie, między warstwami bronze → silver → gold.

Projekt edukacyjny, w którym przenoszę teorię hurtowni danych ze studiów do praktyki.

![Architektura medalionowa projektu](docs/medallion.png)

## Status

| Warstwa    | Zawartość                                            | Status       |
|------------|------------------------------------------------------|--------------|
| **Bronze** | surowy JSON tabeli A, bez zmian (`nbp_bronze_raw`)   | ✅ gotowe    |
| **Silver** | kursy sparsowane do tabel (nagłówek + pozycje), dbt | 🚧 w trakcie |
| **Gold**   | model wymiarowy: wymiary, fakty, widoki analityczne  | 🔜 w planach |

## Jak to działa

```
API NBP  ->  nbp/api.py  ->  nbp/bronze.py  ->  Oracle: nbp_bronze_raw  ->  dbt: silver -> gold
 (HTTP)      (extract)        (load, MERGE)       (CLOB + IS JSON)          (transform, SQL w bazie)
```

- **Extract:** jedno zapytanie HTTP na dzień, odpowiedź zapisywana jako surowy tekst.
- **Load:** `MERGE` po `(table_type, request_date)`, więc ponowne uruchomienie
  jest bezpieczne, a korekty NBP wykrywa hash SHA-256 treści.
- **Transform:** dopiero w bazie, przez [dbt](https://docs.getdbt.com/) (`dbt_nbp/`).
  Python odpowiada za E i L, dbt tylko za T.
- **Odporność:** dni bez publikacji (404) są pomijane, a błąd jednego dnia
  nie przerywa pozostałych.

## Spis treści

- [Wymagania](#wymagania)
- [Struktura](#struktura)
- [Konfiguracja](#konfiguracja)
- [Uruchomienie](#uruchomienie)
- [Transformacje (dbt)](#transformacje-dbt)
- [Tabela `nbp_bronze_raw`](#tabela-nbp_bronze_raw)
- [Rozwiązywanie problemów](#rozwiązywanie-problemów)
- [Plan](#plan)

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
  dbt_nbp/                   # projekt dbt: transformacje bronze -> silver -> gold
    dbt_project.yml          # ustawienia projektu dbt
    models/silver/
      silver.yml             # deklaracja źródła (bronze), freshness, testy
      silver_rate_table.sql  # nagłówek tabeli NBP z JSON-a (JSON_VALUE), 1 wiersz na dzień
  init_db.py                 # wykonuje pliki z sql/ po kolei
  main.py                    # orkiestracja: fetch -> upsert -> commit, dzień po dniu
  .env.example               # wzór konfiguracji połączenia
```

Zasada podziału: `api.py` nie zna bazy, `bronze.py` nie zna HTTP, a `main.py` je łączy.
Python kończy pracę na bronze; wszystko dalej to modele dbt.

## Konfiguracja

### 1. Użytkownik aplikacji (jednorazowo, jako SYSTEM)

Aplikacja nie powinna łączyć się jako `system`. Użytkownika tworzysz ręcznie,
np. w konsoli DB Browser w PyCharmie, połączonej jako `system` z PDB.

1. Upewnij się, że jesteś w PDB, a nie w `CDB$ROOT`:
   ```sql
   SELECT SYS_CONTEXT('USERENV', 'CON_NAME') FROM dual;  -- FREEPDB1
   -- jeśli nie: ALTER SESSION SET CONTAINER = FREEPDB1;
   ```
2. Skopiuj `admin/create_user_example.sql`, wpisz własne
   hasło i wykonaj skrypt.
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

Pobiera tabelę A z ostatnich N dni (domyślnie 7, łącznie z dziś), po jednym
zapytaniu na dzień, i ładuje każdy dzień do bazy z osobnym `commit`.

Liczbę dni (łącznie z dzisiejszym) ustawisz opcją `--days`, np. ostatnie 30 dni:

```bash
uv run python main.py --days 30
```

Wartość musi być liczbą całkowitą >= 1, inaczej skrypt od razu kończy się błędem.
Skrypt pyta API o każdy dzień osobno, więc ograniczenie zakresu pojedynczego
zapytania do NBP nie ma znaczenia.

- **Dni bez publikacji** (weekendy, święta): API zwraca 404. To normalna sytuacja,
  dzień jest pomijany (`no_data` w logu).
- **Błąd jednego dnia** (HTTP lub baza) nie przerywa reszty. Na końcu skrypt
  kończy się kodem `1` i wypisuje listę nieudanych dni.
- **Ponowne uruchomienie jest bezpieczne.** `MERGE` po `(table_type, request_date)`
  wstawia nowy dzień, a istniejący aktualizuje tylko wtedy, gdy zmienił się
  hash SHA-256 treści (NBP czasem koryguje tabele). Dla niezmienionych dni
  `changed=False`.

## Transformacje (dbt)

Warstwy silver i gold buduje [dbt](https://docs.getdbt.com/) z adapterem
[`dbt-oracle`](https://github.com/oracle/dbt-oracle) (oba instalowane przez `uv sync`).
Model to plik `.sql` z jednym `SELECT`; dbt sam tworzy z niego tabelę lub widok,
pilnuje kolejności (`source()` / `ref()`) i uruchamia testy jakości danych.

### Połączenie: `profiles.yml`

Dane logowania dbt trzyma **poza repo**, w `~/.dbt/profiles.yml`
(Windows: `%USERPROFILE%\.dbt\profiles.yml`), w profilu `dbt_nbp`.
Hasła nie wpisuj wprost, użyj `env_var()`:

```yaml
dbt_nbp:
  target: dev
  outputs:
    dev:
      type: oracle
      user: "{{ env_var('DB_USER') }}"
      pass: "{{ env_var('DB_PASS') }}"
      protocol: tcp
      host: localhost
      port: 1521
      service: FREEPDB1
      schema: nbp_app
      threads: 1
```

dbt **nie czyta** pliku `.env`: zmienne muszą być ustawione w powłoce,
w której uruchamiasz `dbt`.

W Oracle schemat = użytkownik, dlatego wszystkie warstwy leżą w schemacie `nbp_app`,
a rozróżnia je prefiks nazwy (`silver_`, `gold_`).

### Komendy

Uruchamiane z katalogu `dbt_nbp/`:

```bash
uv run dbt debug              # test połączenia
uv run dbt source freshness   # czy bronze jest świeże (loaded_at)
uv run dbt build              # buduje modele i uruchamia testy
uv run dbt docs generate      # dokumentacja
uv run dbt docs serve         # podgląd w przeglądarce (z grafem zależności)
```

Pełny cykl: najpierw `main.py` (bronze), potem `dbt build` (silver, gold).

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
| `Env var required but not provided: 'DB_USER'` (dbt) | dbt nie czyta `.env`. Ustaw zmienne w powłoce przed uruchomieniem `dbt`. |

Pomyłkowo utworzonego użytkownika usuniesz jako `system`: `DROP USER nazwa CASCADE;`.

## Testy i lint

Testy nie wymagają sieci ani bazy (API i Oracle są mockowane):

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## Plan

- Warstwa **silver** w dbt (w trakcie: źródło i konfiguracja gotowe, pierwszy model działa): modele `silver_rate_table` (nagłówek) i `silver_rate`
  (kursy, `JSON_TABLE` + `NESTED PATH`), testy jakości i dokumentacja.
- Warstwa **gold**: model wymiarowy (wymiary, fakty, widoki analityczne).

Szczegółowa lista kolejnych kroków: [ROADMAP.md](docs/ROADMAP.md).
