# 79 Baker's — analytics layer

An end-to-end analytics layer for [79bakers.in](https://79bakers.in), a
four-outlet bakery in Ghatkopar East, Vikhroli East and Kanjurmarg East, Mumbai:
order simulator → SQL warehouse → analysis → Power BI model → a recommendation
the owner could act on this week.

**The read:** [What I'd change, and
why](reports/what-id-change-and-why.md)

---

## The honest bit, up front

**The orders are simulated.** The product range, prices, the four outlets and the
BIRTHDAY25 promotion are real, taken from the live site. The order history is
not — the shop has no order database to export, so [`src/00_generate_orders.py`](src/00_generate_orders.py)
builds one, and every assumption it makes is written down in that file rather
than hidden behind a CSV.

That constrains what this project can claim, and the constraint is stated
wherever a number appears. The report separates the findings that follow from
the *structure* of bakery trade — which hold — from the precise magnitudes, which
are the simulator's and should not be quoted. It also flags the one pattern in
the output that is a sampling artefact and must not be read as a finding.

What the project actually demonstrates is the layer: the schema, the metric
definitions, the model, the dashboard, and the judgement about which numbers
deserve a decision. Swap `data/raw/` for a real export and everything downstream
runs unchanged.

---

## What is here

| | |
|---|---|
| **Simulator** | Seeded, documented, and deliberately messy — unidentified walk-ins, cancellations, a mid-series outlet opening, festival ramps. |
| **SQL** | DuckDB. Staging → star schema → analytics. Hour of day is its own dimension. |
| **Python** | The four questions in the brief, plus discount leakage and the identity gap, and eight charts. |
| **Power BI** | Star-schema CSVs, the DAX measure set, a three-page dashboard spec, a theme file. |
| **Report** | What I'd change and why, with the limitations stated rather than buried. |

## Headline findings

- **₹17.1 lakh of discount given away in 18 months** — 5.1% of everything billed.
  37.6% of eligible orders used BIRTHDAY25; the other 62% paid full price for the
  same cakes in the same weeks.
- **44% of revenue arrives between 7pm and 10pm**, and 43% at the weekend. The
  busiest hour of the week is Sunday 7pm.
- **27% of orders have no customer attached** — ₹71.7 lakh unattributable. At the
  counter it is 45%, and walk-in is the largest channel.
- **Best sellers by volume and by money are different lists.** Chocolate Pastry is
  #1 by units and #12 by revenue; Ferrero Rocher is #1 by revenue and #20 by units.
- **Celebration cakes are 31% of orders and 63% of revenue.**
- Repeat rate is **33.6% of customers / 38.9% of orders**, median 48 days apart —
  two numbers that get quoted as each other constantly, so both are named
  explicitly in the model.

## Running it

```bash
pip install -r requirements.txt
```

```bash
python src/00_generate_orders.py    # simulate the order ledger (seeded, ~1 min)
python src/01_build_warehouse.py    # runs sql/01-03, writes data/bakery.duckdb
python src/02_analysis.py           # the four questions + 8 charts
python src/03_export_powerbi.py     # star-schema CSVs for Power BI
```

Each step is idempotent. Then open Power BI Desktop and follow
[powerbi/MEASURES.md](powerbi/MEASURES.md).

## Decisions worth explaining

**Hour of day is a dimension, not a column.** `dim_time` defines the day parts
and the peak-hour flag once, so "peak ordering times" can be sliced without every
visual re-deriving the same CASE expression.

**Unidentified orders get a real key.** They are folded into `customer_key = -1`
so the fact table stays fully joinable, and every customer-level measure filters
that member out explicitly. Left in, one "customer" would be the shop's biggest
account by a wide margin.

**No year-on-year measure exists on this report.** The Kanjurmarg outlet opened
on 15 September 2025. Any YoY comparison spanning that date reads a shop opening
as organic growth. Outlets are compared on revenue per trading day instead —
which also moves Kanjurmarg from "worst outlet" to "new outlet performing
reasonably".

**Customer repeat rate and order repeat share are separate measures with
separate names.** The second is always higher, and it is the one that gets
quoted when someone wants retention to look good.

**A chart showing no effect stayed in.** Repeat rate by first-order type is flat
at roughly 34% either way — cake buyers are no more loyal than pastry buyers.
"Does what they buy first predict whether they come back?" is the obvious
question, and a report that silently omits the answer invites the assumption.

## Two bugs worth recording

Both were found by looking at output that seemed plausible, which is the only way
these get caught:

**Retention appeared to collapse from 33% to 6%.** The simulator picked returning
customers from a pool that grew all series, so each individual customer's chance
of being picked fell as the shop got busier. It looked exactly like a retention
crisis. Fixed by decaying on days-since-*last*-order rather than
days-since-first, and by seeding the pool with the customers the shop already had
on day one instead of starting from zero. A residual drift remains and is flagged
in the report as an artefact rather than presented as a trend.

**The trading day ran to midnight**, and hour 24 wrapped to 00:00, putting 23% of
revenue in a "late" band the shop is not open for. Trading hours are now
09:00–23:00.

## Replacing the simulation with real data

To make this run on the shop's actual orders, capture per order: timestamp,
outlet, channel, phone number (hashed), line items with quantity and unit price,
weight and eggless flag for cakes, discount code, and order status. That is the
full input to `data/raw/` — the SQL and everything after it needs no change.

The single highest-value item on that list is the phone number, because it is the
one that cannot be reconstructed later.

## Layout

```
sql/       01_staging → 02_star_schema → 03_analytics
src/       00_generate_orders → 01_build_warehouse → 02_analysis
           → 03_export_powerbi, viz_style
powerbi/   MEASURES.md, DASHBOARD_SPEC.md, theme.json
reports/   what-id-change-and-why.md
outputs/   8 charts
data/      raw/ (generated), processed/ (generated), bakery.duckdb
```

Charts share their palette with the Power BI theme; the categorical colours were
validated for colourblind separation and contrast against the chart surface.
