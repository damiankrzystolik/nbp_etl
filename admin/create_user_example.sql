-- utworzenie nowego użytkownika tylko dla tej aplikacji
CREATE USER nbp_app IDENTIFIED BY "SilneHaslo123"
  DEFAULT TABLESPACE users
  QUOTA UNLIMITED ON users;

GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE TO nbp_app;

--1. Sprawdź quota i tablespace jako system:

--SELECT tablespace_name, max_bytes FROM dba_ts_quotas WHERE username = 'NBP_APP';
--SELECT default_tablespace FROM dba_users WHERE username = 'NBP_APP';

--Jeśli pierwsze zapytanie nic nie zwraca albo max_bytes to 0, quota nie istnieje.
--2. Nadaj quota:

--ALTER USER nbp_app QUOTA UNLIMITED ON users;

--Jeśli pojawi się błąd, że tablespace USERS nie istnieje,
--sprawdź nazwy: SELECT tablespace_name FROM dba_tablespaces;
--i podstaw właściwą w obu zapytaniach.