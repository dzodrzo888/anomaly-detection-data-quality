CREATE OR REPLACE TABLE `anomally-detection-510612.dq_thesis`.fact_scaled_100 AS
SELECT * REPLACE (
  _row_id + r * 10000000 AS _row_id,
  CASE WHEN r = 0 THEN order_id
       WHEN REGEXP_CONTAINS(order_id, r'^[0-9a-f]{32}$') THEN TO_HEX(MD5(CONCAT(order_id, '#', CAST(r AS STRING))))
       ELSE CONCAT(order_id, '#', CAST(r AS STRING)) END AS order_id)
FROM `anomally-detection-510612.dq_thesis`.fact_order_items, UNNEST(GENERATE_ARRAY(0, 99)) AS r
