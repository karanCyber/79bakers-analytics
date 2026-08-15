-- ============================================================================
-- 01_staging.sql — land the five source files and type them
-- ============================================================================
-- Nothing is filtered here. Cancellations stay in staging so the cancellation
-- rate remains measurable; the fact tables exclude them.
-- {{RAW}} is substituted by src/01_build_warehouse.py.
-- ============================================================================

CREATE OR REPLACE TABLE stg_orders AS
SELECT
    order_id,
    CAST(order_datetime AS TIMESTAMP)          AS order_ts,
    CAST(order_datetime AS DATE)               AS order_date,
    outlet_code,
    CAST(customer_id AS BIGINT)                AS customer_id,
    channel,
    fulfilment,
    CAST(is_cake_order AS BOOLEAN)             AS is_cake_order,
    discount_code,
    CAST(subtotal AS DECIMAL(12, 2))           AS subtotal,
    CAST(discount_amount AS DECIMAL(12, 2))    AS discount_amount,
    CAST(delivery_fee AS DECIMAL(12, 2))       AS delivery_fee,
    CAST(order_total AS DECIMAL(12, 2))        AS order_total,
    status
FROM read_csv_auto('{{RAW}}/orders.csv', header = true);

CREATE OR REPLACE TABLE stg_order_items AS
SELECT
    order_id,
    product_id,
    CAST(quantity AS INTEGER)                  AS quantity,
    CAST(weight_kg AS DOUBLE)                  AS weight_kg,
    CAST(is_eggless AS BOOLEAN)                AS is_eggless,
    CAST(is_custom_design AS BOOLEAN)          AS is_custom_design,
    CAST(unit_price AS DECIMAL(12, 2))         AS unit_price,
    CAST(quantity * unit_price AS DECIMAL(12, 2)) AS line_total
FROM read_csv_auto('{{RAW}}/order_items.csv', header = true);

CREATE OR REPLACE TABLE stg_products AS
SELECT
    product_id, product_name, category,
    CAST(base_price AS DECIMAL(12, 2))         AS base_price,
    CAST(is_premium AS BOOLEAN)                AS is_premium,
    CAST(is_cake AS BOOLEAN)                   AS is_cake
FROM read_csv_auto('{{RAW}}/products.csv', header = true);

CREATE OR REPLACE TABLE stg_outlets AS
SELECT
    outlet_code, outlet_name, area,
    CAST(opened_date AS DATE)                  AS opened_date
FROM read_csv_auto('{{RAW}}/outlets.csv', header = true);

CREATE OR REPLACE TABLE stg_customers AS
SELECT
    CAST(customer_id AS BIGINT)                AS customer_id,
    home_outlet_code,
    CAST(first_seen_date AS DATE)              AS first_seen_date
FROM read_csv_auto('{{RAW}}/customers.csv', header = true);

-- ----------------------------------------------------------------------------
-- Data-quality audit
-- ----------------------------------------------------------------------------
-- The identity-capture number is the one that matters. Every retention figure
-- in this project is computed on the identified subset, and the size of the
-- unidentified remainder sets the honest limit on what can be claimed.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dq_audit AS
SELECT
    count(*)                                                        AS orders_total,
    count(*) FILTER (WHERE status = 'Cancelled')                    AS orders_cancelled,
    round(100.0 * count(*) FILTER (WHERE status = 'Cancelled') / count(*), 2)
                                                                    AS cancelled_pct,
    count(*) FILTER (WHERE customer_id IS NULL)                     AS orders_unidentified,
    round(100.0 * count(*) FILTER (WHERE customer_id IS NULL) / count(*), 2)
                                                                    AS unidentified_pct,
    round(100.0 * count(*) FILTER (WHERE customer_id IS NULL AND channel = 'Walk-in')
          / nullif(count(*) FILTER (WHERE channel = 'Walk-in'), 0), 2)
                                                                    AS walkin_unidentified_pct,
    round(sum(order_total) FILTER (WHERE customer_id IS NULL), 2)   AS unattributed_revenue
FROM stg_orders;
