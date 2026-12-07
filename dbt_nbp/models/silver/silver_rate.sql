WITH bronze AS (
    SELECT * FROM {{ source('bronze', 'nbp_bronze_raw') }}
)
SELECT
    request_date,
    JSON_VALUE(payload, '$[0].table'),
    JSON_VALUE(payload, '$[0].no' RETURNING VARCHAR2(20))  AS table_np,
    json_value(payload, '$[0].effectiveDate' RETURNING DATE) AS Table_date
FROM bronze