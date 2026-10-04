-- Phase 3: integrate the four source services into the central store.
-- Grain: one row per order item. Payments are aggregated per order BEFORE the join,
-- otherwise multiple payment rows would multiply item rows.
--
-- The central "landing" table stores identifiers and timestamps as text, as delivered
-- by the source services. Type and format validity is therefore checked downstream
-- (this is what lets malformed-timestamp anomalies exist at all).

CREATE SCHEMA IF NOT EXISTS warehouse;

CREATE OR REPLACE TABLE warehouse.fact_order_items AS
WITH payments AS (
    SELECT
        order_id,
        sum(payment_value)                                        AS order_payment_value,
        arg_max(payment_type, payment_value)                      AS payment_type,
        max(payment_installments)                                 AS payment_installments,
        count(*)                                                  AS payment_count
    FROM src_payments.order_payments
    GROUP BY order_id
),
items_value AS (
    SELECT order_id, sum(price + freight_value) AS order_items_value, count(*) AS order_item_count
    FROM src_orders.order_items
    GROUP BY order_id
),
categories AS (
    SELECT
        p.*,
        coalesce(t.product_category_name_english,
                 CASE p.product_category_name
                     WHEN 'pc_gamer' THEN 'pc_gamer'
                     WHEN 'portateis_cozinha_e_preparadores_de_alimentos' THEN 'portable_kitchen_and_food_processors'
                 END) AS product_category
    FROM src_catalog.products p
    LEFT JOIN src_catalog.category_translation t USING (product_category_name)
),
joined AS (
    SELECT
        i.order_id,
        i.order_item_id,
        o.customer_id,
        i.product_id,
        i.seller_id,
        o.order_status,
        o.order_purchase_timestamp              AS purchase_ts_t,
        o.order_approved_at                     AS approved_ts_t,
        o.order_delivered_carrier_date          AS delivered_carrier_ts_t,
        o.order_delivered_customer_date         AS delivered_customer_ts_t,
        o.order_estimated_delivery_date         AS estimated_delivery_ts_t,
        i.price,
        i.freight_value,
        pay.order_payment_value,
        iv.order_items_value,
        iv.order_item_count,
        pay.payment_type,
        pay.payment_installments::DOUBLE        AS payment_installments,
        c.product_category,
        c.product_weight_g,
        c.product_length_cm,
        c.product_height_cm,
        c.product_width_cm,
        c.product_photos_qty::DOUBLE            AS product_photos_qty,
        cu.customer_state,
        s.seller_state,
        date_trunc('week', o.order_purchase_timestamp) AS batch_week
    FROM src_orders.order_items i
    JOIN src_orders.orders o              USING (order_id)
    LEFT JOIN payments pay                USING (order_id)
    LEFT JOIN items_value iv              USING (order_id)
    LEFT JOIN categories c                USING (product_id)
    LEFT JOIN src_customers.customers cu  ON cu.customer_id = o.customer_id
    LEFT JOIN src_catalog.sellers s       ON s.seller_id = i.seller_id
)
SELECT
    row_number() OVER (ORDER BY purchase_ts_t, order_id, order_item_id)::BIGINT AS _row_id,
    strftime(batch_week, '%Y-%m-%d')                                            AS _batch_id,
    strftime(batch_week + INTERVAL 7 DAY + INTERVAL 2 HOUR, '%Y-%m-%d %H:%M:%S') AS _source_loaded_at,
    order_id, order_item_id, customer_id, product_id, seller_id, order_status,
    strftime(purchase_ts_t,           '%Y-%m-%d %H:%M:%S') AS purchase_ts,
    strftime(approved_ts_t,           '%Y-%m-%d %H:%M:%S') AS approved_ts,
    strftime(delivered_carrier_ts_t,  '%Y-%m-%d %H:%M:%S') AS delivered_carrier_ts,
    strftime(delivered_customer_ts_t, '%Y-%m-%d %H:%M:%S') AS delivered_customer_ts,
    strftime(estimated_delivery_ts_t, '%Y-%m-%d %H:%M:%S') AS estimated_delivery_ts,
    price, freight_value, order_payment_value, order_items_value, order_item_count,
    payment_type, payment_installments,
    product_category, product_weight_g, product_length_cm, product_height_cm, product_width_cm, product_photos_qty,
    customer_state, seller_state
FROM joined;
