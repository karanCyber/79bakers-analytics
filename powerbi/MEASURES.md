# Power BI model — relationships and DAX

CSVs from `data/processed/`, loaded via **Get Data → Text/CSV**. Apply
`powerbi/theme.json` first (**View → Themes → Browse for themes**).

---

## 1. Relationships

One-to-many, single direction, dimension → fact.

| From (1) | To (many) |
|---|---|
| `dim_date[date_key]` | `fact_orders[date_key]` |
| `dim_date[date_key]` | `fact_order_items[date_key]` |
| `dim_time[hour_key]` | `fact_orders[hour_key]` |
| `dim_outlet[outlet_key]` | `fact_orders[outlet_key]` |
| `dim_outlet[outlet_key]` | `fact_order_items[outlet_key]` |
| `dim_customer[customer_key]` | `fact_orders[customer_key]` |
| `dim_product[product_key]` | `fact_order_items[product_key]` |

Then **Table tools → Mark as date table** on `dim_date` using `date_key`.

`fact_order_items` deliberately carries its own `date_key`, `outlet_key` and
`customer_key` rather than reaching them through `fact_orders`. Fact-to-fact
relationships are how a model ends up with ambiguous filter paths and measures
that change depending on which visual they sit in.

**Disconnected on purpose** — `kpi_summary`, `aov_by_dimension`,
`repeat_summary`, `repeat_by_first_order`, `cohort_retention`,
`product_performance`, `discount_analysis`, `outlet_performance`, `dq_audit`.
These are pre-aggregated in SQL where the logic is reviewable, and relating them
would double-count against the facts.

Hide from report view: every `*_key` on the fact tables.

---

## 2. Measures

All in a dedicated `_Measures` table.

### 2.1 Base

```dax
Revenue = SUM ( fact_orders[order_total] )

Orders = COUNTROWS ( fact_orders )

Subtotal = SUM ( fact_orders[subtotal] )

Discount Given = SUM ( fact_orders[discount_amount] )

Discount % of Subtotal = DIVIDE ( [Discount Given], [Subtotal] )

Units Sold = SUM ( fact_order_items[quantity] )

Lines per Order = DIVIDE ( COUNTROWS ( fact_order_items ), [Orders] )
```

### 2.2 Order value

```dax
Avg Order Value = DIVIDE ( [Revenue], [Orders] )

Median Order Value = MEDIANX ( fact_orders, fact_orders[order_total] )
```

Show both. Mean order value is ₹635 against a median of ₹450, because a
₹1,800 two-kilo cake and a ₹120 pastry run are the same row in the same column.
Planning staffing or stock off the mean alone plans for an order size that
rarely occurs.

```dax
Cake Order % =
DIVIDE ( CALCULATE ( [Orders], fact_orders[is_cake_order] = TRUE () ), [Orders] )

Cake Revenue % =
DIVIDE ( CALCULATE ( [Revenue], fact_orders[is_cake_order] = TRUE () ), [Revenue] )
```

### 2.3 Customers and retention

The guest member is excluded explicitly everywhere. 27% of orders have no
customer attached, and letting `customer_key = -1` count as one customer would
make it the shop's single biggest account.

```dax
Customers =
CALCULATE (
    DISTINCTCOUNT ( fact_orders[customer_key] ),
    fact_orders[customer_key] <> -1
)

Identified Order % =
DIVIDE ( CALCULATE ( [Orders], fact_orders[is_unidentified] = FALSE () ), [Orders] )

Repeat Customer % =
VAR Base = CALCULATE ( COUNTROWS ( dim_customer ), dim_customer[is_unidentified] = FALSE () )
RETURN
    DIVIDE (
        CALCULATE (
            COUNTROWS ( dim_customer ),
            dim_customer[is_repeat_customer] = TRUE (),
            dim_customer[is_unidentified] = FALSE ()
        ),
        Base
    )

Avg Lifetime Spend =
CALCULATE ( AVERAGE ( dim_customer[lifetime_spend] ), dim_customer[is_unidentified] = FALSE () )
```

Two measures that get quoted as each other constantly, so both exist by name:

```dax
-- share of CUSTOMERS who came back
Customer Repeat Rate = [Repeat Customer %]

-- share of ORDERS that are somebody's second or later
Order Repeat Share = SELECTEDVALUE ( repeat_summary[order_repeat_share_pct] ) / 100
```

Order repeat share is always the higher of the two, because returning customers
order more often than one-timers by definition. Putting them on the same page
under distinct labels stops the bigger one being quoted as retention.

### 2.4 Time and trading pattern

```dax
Revenue MoM % =
VAR Prior = CALCULATE ( [Revenue], DATEADD ( dim_date[date_key], -1, MONTH ) )
RETURN DIVIDE ( [Revenue] - Prior, Prior )

Revenue Rolling 28d =
CALCULATE ( [Revenue], DATESINPERIOD ( dim_date[date_key], MAX ( dim_date[date_key] ), -28, DAY ) )

Evening Peak Revenue % =
DIVIDE (
    CALCULATE ( [Revenue], dim_time[is_peak_hour] = TRUE () ),
    CALCULATE ( [Revenue], ALL ( dim_time ) )
)

Weekend Revenue % =
DIVIDE (
    CALCULATE ( [Revenue], dim_date[is_weekend] = TRUE () ),
    CALCULATE ( [Revenue], ALL ( dim_date[is_weekend] ) )
)
```

**Do not put a year-on-year measure on this report.** The Kanjurmarg outlet
opened on 15 September 2025, so any YoY comparison spanning that date reads a
new shop opening as organic growth. Use `Revenue per Trading Day` by outlet, or
compare like-for-like on the three outlets open the whole series:

```dax
Revenue per Trading Day =
DIVIDE ( [Revenue], DISTINCTCOUNT ( fact_orders[date_key] ) )

Like-for-Like Revenue =
CALCULATE ( [Revenue], dim_outlet[opened_mid_series] = FALSE () )
```

### 2.5 Discounting

```dax
Discounted Orders = CALCULATE ( [Orders], fact_orders[used_discount] = TRUE () )

Discount Take-up % =
DIVIDE (
    [Discounted Orders],
    CALCULATE ( [Orders], fact_orders[is_cake_order] = TRUE (), fact_orders[subtotal] > 1000 )
)

Avg Discount per Discounted Order =
DIVIDE ( [Discount Given], [Discounted Orders] )
```

---

## 3. Formatting

| Measure | Format |
|---|---|
| Revenue, Subtotal, Discount Given, AOV, Median Order Value, Avg Lifetime Spend | Currency ₹, 0 dp |
| Orders, Customers, Units Sold, Discounted Orders | Whole number, thousands separator |
| every `… %` measure | Percentage, 1 dp |
| Lines per Order | Decimal, 2 dp |

Indian digit grouping (₹12,34,567) is not a built-in Power BI format. Either
accept international grouping consistently, or add an explicit format string —
do not mix the two across visuals.
