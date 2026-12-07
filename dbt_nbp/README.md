# dbt_nbp

Projekt dbt, który odpowiada za „T” w pipeline ELT: przekształca surowe dane z tabeli
`nbp_bronze_raw` (ładowanej przez `main.py`) w warstwy silver i gold w Oracle.
Modele leżą w `models/` (podfolder na warstwę), źródło bronze i testy jakości są
zadeklarowane w plikach `.yml` obok modeli, a wszystkie obiekty powstają w schemacie
`nbp_app` z prefiksem warstwy (`silver_`, `gold_`).
Połączenie, komendy i konfigurację opisuje [README projektu](../README.md#transformacje-dbt),
a naukę krok po kroku [tutorial dbt](../docs/dbt_tutorial.md).
