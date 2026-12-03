-- Warstwa bronze: surowa odpowiedź API NBP, bez zmian.
-- CLOB zachowuje tekst bajt w bajt - IS JSON odrzuca śmieci na wejściu.
-- Wymaga Oracle 23ai (CREATE TABLE IF NOT EXISTS).
CREATE TABLE IF NOT EXISTS nbp_bronze_raw (
    id              NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_type      VARCHAR2(1)   NOT NULL,   -- "A"
    request_date    DATE          NOT NULL,   -- dzień, o który pytano API
    payload         CLOB          NOT NULL,   -- surowy JSON
    payload_sha256  VARCHAR2(64)  NOT NULL,   -- wykrywanie zmian (korekty NBP)
    loaded_at       TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT uq_bronze_table_day UNIQUE (table_type, request_date),
    CONSTRAINT ck_bronze_json CHECK (payload IS JSON)
);
