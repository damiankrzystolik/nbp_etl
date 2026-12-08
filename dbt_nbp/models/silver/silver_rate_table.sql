WITH bronze AS (
    SELECT * FROM {{ source('bronze', 'nbp_bronze_raw') }}
)
SELECT
    request_date,
    JSON_VALUE(payload, '$[0].table' RETURNING VARCHAR2(1)) as table_name,
    JSON_VALUE(payload, '$[0].no' RETURNING VARCHAR2(20))  AS table_no,
    json_value(payload, '$[0].effectiveDate' RETURNING DATE) AS table_date
FROM bronze