-- ============================================================================
-- 03_analytics.sql — the four questions in the brief, plus what they turn up
-- ============================================================================
-- Average order value · best sellers · repeat-purchase rate · peak ordering
-- times. Each is a table rather than a view so the exports are stable and the
-- Power BI refresh does not re-run the logic.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Headline KPIs
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE kpi_summary AS
WITH o AS (
    SELECT
        count(*)                                            AS orders,
        round(sum(order_total), 2)                          AS revenue,
        round(avg(order_total), 2)                          AS avg_order_value,
        round(median(order_total), 2)                       AS median_order_value,
        round(sum(discount_amount), 2)                      AS discount_given,
        round(100.0 * sum(discount_amount) / sum(subtotal), 2) AS discount_pct_of_subtotal,
        round(100.0 * count(*) FILTER (WHERE is_unidentified) / count(*), 2)
                                                            AS unidentified_order_pct,
        round(100.0 * count(*) FILTER (WHERE is_cake_order) / count(*), 2)
                                                            AS cake_order_pct,
        round(100.0 * sum(order_total) FILTER (WHERE is_cake_order) / sum(order_total), 2)
                                                            AS cake_revenue_pct
    FROM fact_orders
),
c AS (
    SELECT
        count(*)                                            AS customers,
        round(100.0 * count(*) FILTER (WHERE is_repeat_customer) / count(*), 2)
                                                            AS repeat_customer_pct,
        round(avg(lifetime_orders), 2)                      AS avg_orders_per_customer,
        round(avg(lifetime_spend), 2)                       AS avg_lifetime_spend
    FROM dim_customer
    WHERE NOT is_unidentified
),
i AS (
    SELECT round(avg(lines), 2) AS avg_lines_per_order
    FROM (SELECT order_id, count(*) AS lines FROM fact_order_items GROUP BY order_id)
)
SELECT * FROM o, c, i;

-- ----------------------------------------------------------------------------
-- 1. Average order value — cut every way that changes the answer
-- ----------------------------------------------------------------------------
-- AOV as a single number is close to useless here: a walk-in pastry order and a
-- pre-ordered two-kilo cake are the same row in the same column. These cuts are
-- what makes the metric decision-grade.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE aov_by_dimension AS
SELECT 'Channel' AS dimension, channel AS value,
       count(*) AS orders, round(sum(order_total), 2) AS revenue,
       round(avg(order_total), 2) AS aov, round(median(order_total), 2) AS median_order
FROM fact_orders GROUP BY channel
UNION ALL
SELECT 'Fulfilment', fulfilment, count(*), round(sum(order_total), 2),
       round(avg(order_total), 2), round(median(order_total), 2)
FROM fact_orders GROUP BY fulfilment
UNION ALL
SELECT 'Order type', CASE WHEN is_cake_order THEN 'Celebration cake' ELSE 'Counter only' END,
       count(*), round(sum(order_total), 2),
       round(avg(order_total), 2), round(median(order_total), 2)
FROM fact_orders GROUP BY 2
UNION ALL
SELECT 'Outlet', o.outlet_name, count(*), round(sum(f.order_total), 2),
       round(avg(f.order_total), 2), round(median(f.order_total), 2)
FROM fact_orders f JOIN dim_outlet o ON o.outlet_key = f.outlet_key
GROUP BY o.outlet_name
UNION ALL
SELECT 'Day type', CASE WHEN d.is_weekend THEN 'Weekend' ELSE 'Weekday' END,
       count(*), round(sum(f.order_total), 2),
       round(avg(f.order_total), 2), round(median(f.order_total), 2)
FROM fact_orders f JOIN dim_date d ON d.date_key = f.date_key
GROUP BY 2
UNION ALL
SELECT 'Customer segment', c.customer_segment, count(*), round(sum(f.order_total), 2),
       round(avg(f.order_total), 2), round(median(f.order_total), 2)
FROM fact_orders f JOIN dim_customer c ON c.customer_key = f.customer_key
GROUP BY c.customer_segment;

CREATE OR REPLACE TABLE aov_monthly AS
SELECT
    d.month_start,
    count(*)                                                AS orders,
    round(sum(f.order_total), 2)                            AS revenue,
    round(avg(f.order_total), 2)                            AS aov,
    round(median(f.order_total), 2)                         AS median_order,
    round(100.0 * count(*) FILTER (WHERE f.is_cake_order) / count(*), 2) AS cake_order_pct,
    round(100.0 * count(*) FILTER (WHERE f.channel = 'Website') / count(*), 2) AS website_pct
FROM fact_orders f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.month_start
ORDER BY d.month_start;

-- ----------------------------------------------------------------------------
-- 2. Best sellers — by units and by revenue, which are not the same list
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE product_performance AS
WITH sold AS (
    SELECT
        i.product_key,
        count(DISTINCT i.order_id)                          AS orders,
        sum(i.quantity)                                     AS units,
        round(sum(i.line_total), 2)                         AS revenue,
        count(DISTINCT i.customer_key) FILTER (WHERE i.customer_key <> -1) AS buyers,
        round(100.0 * count(*) FILTER (WHERE i.is_eggless) / count(*), 2)  AS eggless_pct,
        round(100.0 * count(*) FILTER (WHERE i.is_custom_design) / count(*), 2)
                                                            AS custom_pct,
        round(avg(i.weight_kg), 2)                          AS avg_weight_kg
    FROM fact_order_items i
    GROUP BY i.product_key
)
SELECT
    p.product_key,
    p.product_name,
    p.category,
    p.price_tier,
    p.is_cake,
    s.orders, s.units, s.revenue, s.buyers,
    s.eggless_pct, s.custom_pct, s.avg_weight_kg,
    round(s.revenue / nullif(s.orders, 0), 2)               AS revenue_per_order,
    row_number() OVER (ORDER BY s.revenue DESC)             AS revenue_rank,
    row_number() OVER (ORDER BY s.units DESC)               AS units_rank,
    round(100.0 * sum(s.revenue) OVER (ORDER BY s.revenue DESC)
          / sum(s.revenue) OVER (), 2)                      AS cumulative_revenue_pct
FROM sold s
JOIN dim_product p ON p.product_key = s.product_key;

-- ----------------------------------------------------------------------------
-- 3. Repeat purchase
-- ----------------------------------------------------------------------------
-- Two different questions get confused with each other constantly:
--   * what share of CUSTOMERS come back  (customer repeat rate)
--   * what share of ORDERS are repeats   (order repeat share)
-- The second is always higher, because returning customers order more often.
-- Both are computed here so neither can be quoted as the other.
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE repeat_summary AS
WITH sequenced AS (
    SELECT
        customer_key,
        order_id,
        date_key,
        order_total,
        row_number() OVER (PARTITION BY customer_key ORDER BY order_ts) AS order_seq,
        date_diff('day',
            lag(date_key) OVER (PARTITION BY customer_key ORDER BY order_ts),
            date_key)                                       AS days_since_prior
    FROM fact_orders
    WHERE customer_key <> -1
)
SELECT
    count(DISTINCT customer_key)                            AS customers,
    count(*)                                                AS identified_orders,
    round(100.0 * count(*) FILTER (WHERE order_seq > 1) / count(*), 2)
                                                            AS order_repeat_share_pct,
    round(100.0 * count(DISTINCT customer_key) FILTER (WHERE order_seq > 1)
          / count(DISTINCT customer_key), 2)                AS customer_repeat_rate_pct,
    round(median(days_since_prior), 1)                      AS median_days_between_orders,
    round(avg(order_total) FILTER (WHERE order_seq = 1), 2) AS avg_first_order,
    round(avg(order_total) FILTER (WHERE order_seq > 1), 2) AS avg_repeat_order
FROM sequenced;

CREATE OR REPLACE TABLE repeat_by_first_order AS
-- Does what someone buys first predict whether they come back? The most
-- actionable version of the retention question, because the shop can influence
-- the first order.
WITH firsts AS (
    SELECT DISTINCT ON (f.customer_key)
        f.customer_key, f.order_id, f.is_cake_order, f.channel, f.order_total
    FROM fact_orders f
    WHERE f.customer_key <> -1
    ORDER BY f.customer_key, f.order_ts
)
SELECT
    CASE WHEN fi.is_cake_order THEN 'First order was a cake'
         ELSE 'First order was counter only' END            AS first_order_type,
    fi.channel                                              AS first_channel,
    count(*)                                                AS customers,
    round(100.0 * count(*) FILTER (WHERE c.is_repeat_customer) / count(*), 2)
                                                            AS repeat_rate_pct,
    round(avg(c.lifetime_orders), 2)                        AS avg_lifetime_orders,
    round(avg(c.lifetime_spend), 2)                         AS avg_lifetime_spend
FROM firsts fi
JOIN dim_customer c ON c.customer_key = fi.customer_key
GROUP BY 1, 2
ORDER BY customers DESC;

CREATE OR REPLACE TABLE cohort_retention AS
-- Month-on-month retention by acquisition cohort. Reported in months since
-- first order so cohorts of different ages line up.
WITH orders AS (
    SELECT
        f.customer_key,
        c.cohort_month,
        date_diff('month', c.cohort_month, date_trunc('month', f.date_key)) AS month_offset
    FROM fact_orders f
    JOIN dim_customer c ON c.customer_key = f.customer_key
    WHERE NOT c.is_unidentified
),
sized AS (
    SELECT cohort_month, count(DISTINCT customer_key) AS cohort_size
    FROM orders WHERE month_offset = 0 GROUP BY cohort_month
)
SELECT
    o.cohort_month,
    s.cohort_size,
    o.month_offset,
    count(DISTINCT o.customer_key)                          AS active_customers,
    round(100.0 * count(DISTINCT o.customer_key) / s.cohort_size, 2) AS retention_pct
FROM orders o
JOIN sized s USING (cohort_month)
GROUP BY o.cohort_month, s.cohort_size, o.month_offset
ORDER BY o.cohort_month, o.month_offset;

-- ----------------------------------------------------------------------------
-- 4. Peak ordering times
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE demand_by_hour AS
SELECT
    t.hour_key,
    t.hour_label,
    t.day_part,
    d.day_name,
    d.day_of_week_number,
    d.is_weekend,
    count(*)                                                AS orders,
    round(sum(f.order_total), 2)                            AS revenue,
    round(avg(f.order_total), 2)                            AS aov,
    count(*) FILTER (WHERE f.is_cake_order)                 AS cake_orders
FROM fact_orders f
JOIN dim_time t ON t.hour_key = f.hour_key
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY ALL
ORDER BY d.day_of_week_number, t.hour_key;

CREATE OR REPLACE TABLE demand_daily AS
SELECT
    d.date_key,
    d.day_name,
    d.is_weekend,
    count(*)                                                AS orders,
    round(sum(f.order_total), 2)                            AS revenue,
    count(*) FILTER (WHERE f.is_cake_order)                 AS cake_orders
FROM fact_orders f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY ALL
ORDER BY d.date_key;

-- ----------------------------------------------------------------------------
-- Discount leakage — not in the brief, but it is the largest number the
-- analysis turns up and leaving it out would be the wrong call
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE discount_analysis AS
WITH eligible AS (
    SELECT
        *,
        subtotal > 1000 AND is_cake_order                   AS is_eligible
    FROM fact_orders
)
SELECT
    CASE WHEN used_discount THEN 'BIRTHDAY25 applied' ELSE 'No code' END AS discount_state,
    is_eligible,
    count(*)                                                AS orders,
    round(sum(subtotal), 2)                                 AS subtotal,
    round(sum(discount_amount), 2)                          AS discount_given,
    round(sum(order_total), 2)                              AS revenue,
    round(avg(subtotal), 2)                                 AS avg_subtotal,
    round(avg(order_total), 2)                              AS avg_realised
FROM eligible
GROUP BY 1, 2
ORDER BY orders DESC;

CREATE OR REPLACE TABLE discount_monthly AS
SELECT
    d.month_start,
    count(*) FILTER (WHERE f.used_discount)                 AS discounted_orders,
    round(sum(f.discount_amount), 2)                        AS discount_given,
    round(100.0 * sum(f.discount_amount) / sum(f.subtotal), 2) AS discount_pct_of_subtotal
FROM fact_orders f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY d.month_start
ORDER BY d.month_start;

-- ----------------------------------------------------------------------------
-- Outlet comparison, respecting the mid-series opening
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE outlet_performance AS
SELECT
    o.outlet_key,
    o.outlet_name,
    o.area,
    o.opened_date,
    o.opened_mid_series,
    count(*)                                                AS orders,
    round(sum(f.order_total), 2)                            AS revenue,
    round(avg(f.order_total), 2)                            AS aov,
    count(DISTINCT f.date_key)                              AS trading_days,
    -- Per trading day, so the newest outlet is compared fairly against the
    -- three that have been open the whole series.
    round(count(*) * 1.0 / count(DISTINCT f.date_key), 1)   AS orders_per_day,
    round(sum(f.order_total) / count(DISTINCT f.date_key), 2) AS revenue_per_day,
    round(100.0 * count(*) FILTER (WHERE f.is_cake_order) / count(*), 2) AS cake_order_pct,
    round(100.0 * count(*) FILTER (WHERE f.is_unidentified) / count(*), 2)
                                                            AS unidentified_pct
FROM fact_orders f
JOIN dim_outlet o ON o.outlet_key = f.outlet_key
GROUP BY ALL
ORDER BY revenue DESC;
