SELECT 100 AS factor, COUNT(*) AS n_rows, COUNTIF(any_violation) AS flagged FROM (
WITH dup AS (
  SELECT _row_id, ROW_NUMBER() OVER (PARTITION BY order_id, order_item_id
                                     ORDER BY _source_loaded_at, _row_id) AS rn
  FROM `anomally-detection-510612.dq_thesis`.fact_scaled_100
),
cat AS (SELECT product_id, ANY_VALUE(product_category) AS product_category FROM `anomally-detection-510612.dq_thesis`.catalog_categories GROUP BY product_id)
SELECT
    f._row_id,
    f._batch_id,
    COALESCE(f.order_id IS NULL, FALSE) AS not_null__order_id,
    COALESCE(f.customer_id IS NULL, FALSE) AS not_null__customer_id,
    COALESCE(f.product_id IS NULL, FALSE) AS not_null__product_id,
    COALESCE(f.seller_id IS NULL, FALSE) AS not_null__seller_id,
    COALESCE(f.order_item_id IS NULL, FALSE) AS not_null__order_item_id,
    COALESCE(f.purchase_ts IS NULL, FALSE) AS not_null__purchase_ts,
    COALESCE(f.approved_ts IS NULL, FALSE) AS not_null__approved_ts,
    COALESCE(f.estimated_delivery_ts IS NULL, FALSE) AS not_null__estimated_delivery_ts,
    COALESCE(f.price IS NULL, FALSE) AS not_null__price,
    COALESCE(f.freight_value IS NULL, FALSE) AS not_null__freight_value,
    COALESCE(f.order_payment_value IS NULL, FALSE) AS not_null__order_payment_value,
    COALESCE(f.payment_installments IS NULL, FALSE) AS not_null__payment_installments,
    COALESCE(f.product_weight_g IS NULL, FALSE) AS not_null__product_weight_g,
    COALESCE(f.product_length_cm IS NULL, FALSE) AS not_null__product_length_cm,
    COALESCE(f.product_height_cm IS NULL, FALSE) AS not_null__product_height_cm,
    COALESCE(f.product_width_cm IS NULL, FALSE) AS not_null__product_width_cm,
    COALESCE(f.product_photos_qty IS NULL, FALSE) AS not_null__product_photos_qty,
    COALESCE(f.order_status IS NULL, FALSE) AS not_null__order_status,
    COALESCE(f.payment_type IS NULL, FALSE) AS not_null__payment_type,
    COALESCE(f.product_category IS NULL, FALSE) AS not_null__product_category,
    COALESCE(f.customer_state IS NULL, FALSE) AS not_null__customer_state,
    COALESCE(f.seller_state IS NULL, FALSE) AS not_null__seller_state,
    COALESCE(f.order_status = 'delivered' AND f.delivered_customer_ts IS NULL, FALSE) AS not_null_if_delivered__delivered_customer_ts,
    COALESCE(NOT REGEXP_CONTAINS(f.order_id, r'^[0-9a-f]{32}$'), FALSE) AS regex_id__order_id,
    COALESCE(NOT REGEXP_CONTAINS(f.customer_id, r'^[0-9a-f]{32}$'), FALSE) AS regex_id__customer_id,
    COALESCE(NOT REGEXP_CONTAINS(f.product_id, r'^[0-9a-f]{32}$'), FALSE) AS regex_id__product_id,
    COALESCE(NOT REGEXP_CONTAINS(f.seller_id, r'^[0-9a-f]{32}$'), FALSE) AS regex_id__seller_id,
    COALESCE(NOT REGEXP_CONTAINS(f.purchase_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) AS regex_ts__purchase_ts,
    COALESCE(NOT REGEXP_CONTAINS(f.approved_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) AS regex_ts__approved_ts,
    COALESCE(NOT REGEXP_CONTAINS(f.delivered_carrier_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) AS regex_ts__delivered_carrier_ts,
    COALESCE(NOT REGEXP_CONTAINS(f.delivered_customer_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) AS regex_ts__delivered_customer_ts,
    COALESCE(NOT REGEXP_CONTAINS(f.estimated_delivery_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) AS regex_ts__estimated_delivery_ts,
    COALESCE(f.order_status NOT IN ('approved', 'canceled', 'delivered', 'invoiced', 'processing', 'shipped'), FALSE) AS in_set__order_status,
    COALESCE(f.payment_type NOT IN ('boleto', 'credit_card', 'debit_card', 'voucher'), FALSE) AS in_set__payment_type,
    COALESCE(f.product_category NOT IN ('agro_industry_and_commerce', 'air_conditioning', 'art', 'arts_and_craftmanship', 'audio', 'auto', 'baby', 'bed_bath_table', 'books_general_interest', 'books_imported', 'books_technical', 'cds_dvds_musicals', 'christmas_supplies', 'cine_photo', 'computers', 'computers_accessories', 'consoles_games', 'construction_tools_construction', 'construction_tools_lights', 'construction_tools_safety', 'cool_stuff', 'costruction_tools_garden', 'costruction_tools_tools', 'diapers_and_hygiene', 'drinks', 'dvds_blu_ray', 'electronics', 'fashio_female_clothing', 'fashion_bags_accessories', 'fashion_childrens_clothes', 'fashion_male_clothing', 'fashion_shoes', 'fashion_sport', 'fashion_underwear_beach', 'fixed_telephony', 'flowers', 'food', 'food_drink', 'furniture_bedroom', 'furniture_decor', 'furniture_living_room', 'furniture_mattress_and_upholstery', 'garden_tools', 'health_beauty', 'home_appliances', 'home_appliances_2', 'home_comfort_2', 'home_confort', 'home_construction', 'housewares', 'industry_commerce_and_business', 'kitchen_dining_laundry_garden_furniture', 'la_cuisine', 'luggage_accessories', 'market_place', 'music', 'musical_instruments', 'office_furniture', 'party_supplies', 'pc_gamer', 'perfumery', 'pet_shop', 'security_and_services', 'signaling_and_security', 'small_appliances', 'small_appliances_home_oven_and_coffee', 'sports_leisure', 'stationery', 'tablets_printing_image', 'telephony', 'toys', 'watches_gifts'), FALSE) AS in_set__product_category,
    COALESCE(f.customer_state NOT IN ('AC', 'AL', 'AM', 'AP', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MG', 'MS', 'MT', 'PA', 'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RO', 'RR', 'RS', 'SC', 'SE', 'SP', 'TO'), FALSE) AS in_set__customer_state,
    COALESCE(f.seller_state NOT IN ('AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MG', 'MS', 'MT', 'PA', 'PB', 'PE', 'PR', 'RJ', 'RN', 'RO', 'RS', 'SC', 'SE', 'SP'), FALSE) AS in_set__seller_state,
    COALESCE(f.price <= 0, FALSE) AS range__price,
    COALESCE(f.order_payment_value <= 0, FALSE) AS range__order_payment_value,
    COALESCE(f.product_weight_g <= 0, FALSE) AS range__product_weight_g,
    COALESCE(f.product_length_cm <= 0, FALSE) AS range__product_length_cm,
    COALESCE(f.product_height_cm <= 0, FALSE) AS range__product_height_cm,
    COALESCE(f.product_width_cm <= 0, FALSE) AS range__product_width_cm,
    COALESCE(f.freight_value < 0, FALSE) AS range__freight_value,
    COALESCE(f.product_photos_qty < 1, FALSE) AS range__product_photos_qty,
    COALESCE((f.payment_installments < 1 OR f.payment_installments > 24), FALSE) AS range__payment_installments,
    COALESCE(dup.rn > 1, FALSE) AS unique__order_id_order_item_id,
    COALESCE(f.customer_id IS NOT NULL AND cu.customer_id IS NULL, FALSE) AS fk__customer_id,
    COALESCE(f.product_id IS NOT NULL AND pr.product_id IS NULL, FALSE) AS fk__product_id,
    COALESCE(f.seller_id IS NOT NULL AND se.seller_id IS NULL, FALSE) AS fk__seller_id,
    COALESCE(f.product_category <> cat.product_category, FALSE) AS fd__product_category,
    COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.approved_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) AS order__approved_ts_ge_purchase_ts,
    COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_carrier_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) AS order__delivered_carrier_ts_ge_purchase_ts,
    COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_customer_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) AS order__delivered_customer_ts_ge_purchase_ts,
    COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_customer_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_carrier_ts), FALSE) AS order__delivered_customer_ts_ge_delivered_carrier_ts,
    COALESCE(ABS(f.order_payment_value - f.order_items_value) > 1.0, FALSE) AS payment_equals_items,
    (COALESCE(f.order_id IS NULL, FALSE) OR COALESCE(f.customer_id IS NULL, FALSE) OR COALESCE(f.product_id IS NULL, FALSE) OR COALESCE(f.seller_id IS NULL, FALSE) OR COALESCE(f.order_item_id IS NULL, FALSE) OR COALESCE(f.purchase_ts IS NULL, FALSE) OR COALESCE(f.approved_ts IS NULL, FALSE) OR COALESCE(f.estimated_delivery_ts IS NULL, FALSE) OR COALESCE(f.price IS NULL, FALSE) OR COALESCE(f.freight_value IS NULL, FALSE) OR COALESCE(f.order_payment_value IS NULL, FALSE) OR COALESCE(f.payment_installments IS NULL, FALSE) OR COALESCE(f.product_weight_g IS NULL, FALSE) OR COALESCE(f.product_length_cm IS NULL, FALSE) OR COALESCE(f.product_height_cm IS NULL, FALSE) OR COALESCE(f.product_width_cm IS NULL, FALSE) OR COALESCE(f.product_photos_qty IS NULL, FALSE) OR COALESCE(f.order_status IS NULL, FALSE) OR COALESCE(f.payment_type IS NULL, FALSE) OR COALESCE(f.product_category IS NULL, FALSE) OR COALESCE(f.customer_state IS NULL, FALSE) OR COALESCE(f.seller_state IS NULL, FALSE) OR COALESCE(f.order_status = 'delivered' AND f.delivered_customer_ts IS NULL, FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.order_id, r'^[0-9a-f]{32}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.customer_id, r'^[0-9a-f]{32}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.product_id, r'^[0-9a-f]{32}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.seller_id, r'^[0-9a-f]{32}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.purchase_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.approved_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.delivered_carrier_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.delivered_customer_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) OR COALESCE(NOT REGEXP_CONTAINS(f.estimated_delivery_ts, r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$'), FALSE) OR COALESCE(f.order_status NOT IN ('approved', 'canceled', 'delivered', 'invoiced', 'processing', 'shipped'), FALSE) OR COALESCE(f.payment_type NOT IN ('boleto', 'credit_card', 'debit_card', 'voucher'), FALSE) OR COALESCE(f.product_category NOT IN ('agro_industry_and_commerce', 'air_conditioning', 'art', 'arts_and_craftmanship', 'audio', 'auto', 'baby', 'bed_bath_table', 'books_general_interest', 'books_imported', 'books_technical', 'cds_dvds_musicals', 'christmas_supplies', 'cine_photo', 'computers', 'computers_accessories', 'consoles_games', 'construction_tools_construction', 'construction_tools_lights', 'construction_tools_safety', 'cool_stuff', 'costruction_tools_garden', 'costruction_tools_tools', 'diapers_and_hygiene', 'drinks', 'dvds_blu_ray', 'electronics', 'fashio_female_clothing', 'fashion_bags_accessories', 'fashion_childrens_clothes', 'fashion_male_clothing', 'fashion_shoes', 'fashion_sport', 'fashion_underwear_beach', 'fixed_telephony', 'flowers', 'food', 'food_drink', 'furniture_bedroom', 'furniture_decor', 'furniture_living_room', 'furniture_mattress_and_upholstery', 'garden_tools', 'health_beauty', 'home_appliances', 'home_appliances_2', 'home_comfort_2', 'home_confort', 'home_construction', 'housewares', 'industry_commerce_and_business', 'kitchen_dining_laundry_garden_furniture', 'la_cuisine', 'luggage_accessories', 'market_place', 'music', 'musical_instruments', 'office_furniture', 'party_supplies', 'pc_gamer', 'perfumery', 'pet_shop', 'security_and_services', 'signaling_and_security', 'small_appliances', 'small_appliances_home_oven_and_coffee', 'sports_leisure', 'stationery', 'tablets_printing_image', 'telephony', 'toys', 'watches_gifts'), FALSE) OR COALESCE(f.customer_state NOT IN ('AC', 'AL', 'AM', 'AP', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MG', 'MS', 'MT', 'PA', 'PB', 'PE', 'PI', 'PR', 'RJ', 'RN', 'RO', 'RR', 'RS', 'SC', 'SE', 'SP', 'TO'), FALSE) OR COALESCE(f.seller_state NOT IN ('AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MG', 'MS', 'MT', 'PA', 'PB', 'PE', 'PR', 'RJ', 'RN', 'RO', 'RS', 'SC', 'SE', 'SP'), FALSE) OR COALESCE(f.price <= 0, FALSE) OR COALESCE(f.order_payment_value <= 0, FALSE) OR COALESCE(f.product_weight_g <= 0, FALSE) OR COALESCE(f.product_length_cm <= 0, FALSE) OR COALESCE(f.product_height_cm <= 0, FALSE) OR COALESCE(f.product_width_cm <= 0, FALSE) OR COALESCE(f.freight_value < 0, FALSE) OR COALESCE(f.product_photos_qty < 1, FALSE) OR COALESCE((f.payment_installments < 1 OR f.payment_installments > 24), FALSE) OR COALESCE(dup.rn > 1, FALSE) OR COALESCE(f.customer_id IS NOT NULL AND cu.customer_id IS NULL, FALSE) OR COALESCE(f.product_id IS NOT NULL AND pr.product_id IS NULL, FALSE) OR COALESCE(f.seller_id IS NOT NULL AND se.seller_id IS NULL, FALSE) OR COALESCE(f.product_category <> cat.product_category, FALSE) OR COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.approved_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) OR COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_carrier_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) OR COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_customer_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.purchase_ts), FALSE) OR COALESCE(SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_customer_ts) < SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', f.delivered_carrier_ts), FALSE) OR COALESCE(ABS(f.order_payment_value - f.order_items_value) > 1.0, FALSE)) AS any_violation
FROM `anomally-detection-510612.dq_thesis`.fact_scaled_100 f
JOIN dup USING (_row_id)
LEFT JOIN `anomally-detection-510612.dq_thesis`.customers cu ON cu.customer_id = f.customer_id
LEFT JOIN `anomally-detection-510612.dq_thesis`.products  pr ON pr.product_id  = f.product_id
LEFT JOIN `anomally-detection-510612.dq_thesis`.sellers   se ON se.seller_id   = f.seller_id
LEFT JOIN cat ON cat.product_id = f.product_id
) AS r
