-- Phase 4: the clean reference ("ground truth normal"). Never modified after creation.
-- Each rule below removes one class of natural issue found in profiling
-- (see docs/natural_issues.md). Legitimate nulls (no delivery date for orders that
-- were never delivered) are deliberately KEPT: they test the false-positive rate of
-- the rule baseline.

CREATE OR REPLACE TABLE warehouse.clean_removal_log AS
WITH flagged AS (
    SELECT
        _row_id,
        CASE
            WHEN purchase_ts <  '2017-01-01' OR purchase_ts >= '2018-09-01'            THEN 'outside_study_window'
            WHEN order_payment_value IS NULL                                            THEN 'order_without_payment'
            WHEN product_category IS NULL                                               THEN 'product_category_missing'
            WHEN product_weight_g IS NULL OR product_weight_g <= 0
                 OR product_length_cm IS NULL OR product_height_cm IS NULL
                 OR product_width_cm IS NULL OR product_photos_qty IS NULL             THEN 'product_attributes_missing_or_zero'
            WHEN payment_type = 'not_defined' OR payment_installments < 1               THEN 'invalid_payment_attributes'
            WHEN abs(order_payment_value - order_items_value) > 1.0                     THEN 'payment_items_mismatch'
            WHEN delivered_carrier_ts < purchase_ts
                 OR delivered_customer_ts < delivered_carrier_ts
                 OR approved_ts < purchase_ts                                           THEN 'impossible_timestamp_order'
            WHEN order_status = 'delivered' AND (delivered_customer_ts IS NULL
                 OR delivered_carrier_ts IS NULL OR approved_ts IS NULL)               THEN 'delivered_without_dates'
        END AS reason
    FROM warehouse.fact_order_items
)
SELECT * FROM flagged WHERE reason IS NOT NULL;

CREATE OR REPLACE TABLE warehouse.fact_order_items_clean AS
SELECT f.*
FROM warehouse.fact_order_items f
ANTI JOIN warehouse.clean_removal_log r USING (_row_id)
ORDER BY f._row_id;
