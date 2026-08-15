-- ============================================================================
-- 02_star_schema.sql — dimensional model
-- ============================================================================
-- fact_orders      : one row per completed order
-- fact_order_items : one row per line on a completed order
-- dim_date / dim_time / dim_product / dim_customer / dim_outlet
--
-- Cancelled orders are excluded from both facts. They are 0.8% of the book and
-- keeping them would inflate revenue by money that never arrived.
-- ============================================================================

CREATE OR REPLACE TABLE dim_date AS
WITH bounds AS (
    SELECT min(order_date) AS d0, max(order_date) AS d1 FROM stg_orders
),
spine AS (
    SELECT unnest(generate_series(
        (SELECT d0 FROM bounds), (SELECT d1 FROM bounds), INTERVAL 1 DAY
    ))::DATE AS date_key
)
SELECT
    date_key,
    year(date_key)                                          AS year,
    quarter(date_key)                                       AS quarter,
    month(date_key)                                         AS month_number,
    monthname(date_key)                                     AS month_name,
    strftime(date_key, '%Y-%m')                             AS year_month,
    date_trunc('month', date_key)                           AS month_start,
    date_trunc('week', date_key)                            AS week_start,
    dayofweek(date_key)                                     AS day_of_week_number,
    dayname(date_key)                                       AS day_name,
    dayofweek(date_key) IN (0, 6)                           AS is_weekend,
    -- Nov-Feb carries the wedding and party trade; Jun-Jul is the monsoon.
    month(date_key) IN (11, 12, 1, 2)                       AS is_party_season,
    month(date_key) IN (6, 7)                               AS is_monsoon
FROM spine;

-- ----------------------------------------------------------------------------
-- dim_time — hour of day as its own dimension
-- ----------------------------------------------------------------------------
-- Hour lives in a dimension rather than as a number on the fact, so "peak
-- ordering times" can be sliced by day part without every visual re-deriving
-- the same CASE expression, and so the staffing labels are defined once.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_time AS
SELECT
    hour_key,
    printf('%02d:00', hour_key)                             AS hour_label,
    CASE
        WHEN hour_key < 12                THEN 'Morning (09-12)'
        WHEN hour_key < 16                THEN 'Afternoon (12-16)'
        WHEN hour_key < 19                THEN 'Early evening (16-19)'
        WHEN hour_key < 22                THEN 'Evening peak (19-22)'
        ELSE 'Closing hour (22-23)'
    END                                                     AS day_part,
    hour_key BETWEEN 19 AND 21                              AS is_peak_hour
FROM (SELECT unnest(generate_series(0, 23)) AS hour_key);

CREATE OR REPLACE TABLE dim_outlet AS
SELECT
    o.outlet_code                                           AS outlet_key,
    o.outlet_name,
    o.area,
    o.opened_date,
    o.opened_date > (SELECT min(order_date) FROM stg_orders) AS opened_mid_series
FROM stg_outlets o;

CREATE OR REPLACE TABLE dim_product AS
SELECT
    p.product_id                                            AS product_key,
    p.product_name,
    p.category,
    p.base_price,
    p.is_premium,
    p.is_cake,
    CASE
        WHEN p.base_price >= 700 THEN 'Premium'
        WHEN p.base_price >= 450 THEN 'Core'
        WHEN p.base_price >= 90  THEN 'Treat'
        ELSE 'Everyday'
    END                                                     AS price_tier
FROM stg_products p;

-- ----------------------------------------------------------------------------
-- Facts
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE fact_orders AS
SELECT
    o.order_id,
    o.order_ts,
    o.order_date                                            AS date_key,
    hour(o.order_ts)                                        AS hour_key,
    o.outlet_code                                           AS outlet_key,
    coalesce(o.customer_id, -1)                             AS customer_key,
    o.customer_id IS NULL                                   AS is_unidentified,
    o.channel,
    o.fulfilment,
    o.is_cake_order,
    o.discount_code IS NOT NULL                             AS used_discount,
    o.subtotal,
    o.discount_amount,
    o.delivery_fee,
    o.order_total
FROM stg_orders o
WHERE o.status = 'Completed';

CREATE OR REPLACE TABLE fact_order_items AS
SELECT
    i.order_id,
    i.product_id                                            AS product_key,
    o.date_key,
    o.outlet_key,
    o.customer_key,
    i.quantity,
    i.weight_kg,
    i.is_eggless,
    i.is_custom_design,
    i.unit_price,
    i.line_total
FROM stg_order_items i
JOIN fact_orders o USING (order_id);

-- ----------------------------------------------------------------------------
-- dim_customer — built from the identified orders only
-- ----------------------------------------------------------------------------
-- The guest member (-1) is added explicitly so the fact table joins cleanly,
-- and is flagged so every retention measure can exclude it. Rolling it in
-- silently would make one "customer" look like the shop's best account.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE dim_customer AS
WITH base AS (
    SELECT
        customer_key,
        min(date_key)                                       AS first_order_date,
        max(date_key)                                       AS last_order_date,
        count(*)                                            AS lifetime_orders,
        round(sum(order_total), 2)                          AS lifetime_spend,
        round(avg(order_total), 2)                          AS avg_order_value,
        count(*) FILTER (WHERE is_cake_order)               AS cake_orders,
        any_value(outlet_key)                               AS first_outlet,
        count(DISTINCT outlet_key)                          AS outlets_visited
    FROM fact_orders
    GROUP BY customer_key
),
snapshot AS (SELECT max(date_key) AS max_date FROM fact_orders)
SELECT
    b.customer_key,
    b.customer_key = -1                                     AS is_unidentified,
    b.first_order_date,
    date_trunc('month', b.first_order_date)                 AS cohort_month,
    b.last_order_date,
    b.lifetime_orders,
    b.lifetime_spend,
    b.avg_order_value,
    b.cake_orders,
    b.first_outlet,
    b.outlets_visited,
    date_diff('day', b.last_order_date, s.max_date)         AS recency_days,
    date_diff('day', b.first_order_date, b.last_order_date) AS tenure_days,
    b.lifetime_orders > 1                                   AS is_repeat_customer,
    CASE
        WHEN b.customer_key = -1                            THEN 'Unidentified'
        WHEN b.lifetime_orders = 1                          THEN 'One-time'
        WHEN b.lifetime_orders <= 3                         THEN 'Occasional'
        WHEN b.lifetime_orders <= 8                         THEN 'Regular'
        ELSE 'Loyal'
    END                                                     AS customer_segment
FROM base b
CROSS JOIN snapshot s;
