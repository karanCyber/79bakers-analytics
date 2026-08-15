# Dashboard specification

Three pages, 1280 × 720, 12-column grid. This is a report for a shop owner, not
an analyst — so each page answers one question in its title, and every visual on
it either answers that question or is cut.

Two rules throughout: **no dual-axis visuals** (two y-scales in one chart is the
fastest way to invent a correlation), and **no pie charts** — every category
split here has more than four slices and belongs in a sorted bar.

---

## Page 1 — How is the shop doing?

**Filters:** date range · outlet · channel

**Row 1 — KPI cards, six across:** `[Revenue]`, `[Orders]`, `[Avg Order Value]`,
`[Median Order Value]`, `[Repeat Customer %]`, `[Discount % of Subtotal]`.

Each card carries a month-on-month delta with an arrow and the words "vs last
month", not colour alone.

**Row 2, left 8 — Monthly revenue**, line, `dim_date[month_start]`. Add a
constant line at the 18-month mean.

**Row 2, right 4 — Revenue by outlet**, horizontal bar, sorted descending, using
**`[Revenue per Trading Day]` not `[Revenue]`**. Kanjurmarg has been open 319 of
the 546 days; ranking outlets on total revenue marks the newest one as the worst
performer when on a per-day basis it is the strongest.

**Row 3, left 6 — Revenue by channel**, bar with `[Avg Order Value]` shown as a
label, sorted by revenue.

**Row 3, right 6 — Data quality card.** `[Identified Order %]` as a large
number, with a one-line text box: *"27% of orders have no customer attached, so
every retention figure on page 3 describes the other 73%."* This is on page one
on purpose — a caveat discovered on page three is a caveat that arrives too
late.

---

## Page 2 — What sells, and when?

**Filters:** date range · outlet · category · price tier

**Top left, 7 — Hour × weekday heatmap.** Matrix from `demand_by_hour`, rows =
`day_name` (sorted Monday first via **Sort by column** on
`day_of_week_number`), columns = `hour_label`, values = `[Orders]`, single blue
ramp.

Sequential, not diverging: order counts have no meaningful midpoint, and a
red-to-green scale would imply quiet hours are bad rather than simply quiet.

**Top right, 5 — Revenue by day part**, bar, sorted by the natural time order
rather than by value — this is the one chart on the report where the category
order carries meaning and must not be sorted descending.

**Bottom left, 6 — Top products by revenue**, horizontal bar, top 12.

**Bottom right, 6 — Top products by units**, horizontal bar, top 12.

These two sit side by side deliberately. Chocolate Pastry is **#1 by units and
#12 by revenue**; Ferrero Rocher is **#1 by revenue and #20 by units**. A single
"best sellers" chart answers whichever question its axis happens to use and
hides the other. Add a text box between them: *"Volume tells you what to bake.
Revenue tells you what to promote. They are different lists."*

---

## Page 3 — Who comes back?

**Filters:** date range · outlet · customer segment

**Top row — three cards:** `[Customers]`, `[Customer Repeat Rate]`,
`[Order Repeat Share]`, the last two labelled in full so neither can be quoted
as the other.

**Left 7 — Cohort retention matrix** from `cohort_retention`, rows =
`cohort_month`, columns = `month_offset`, values = `retention_pct`, single blue
ramp, month 0 excluded (it is 100% by construction).

Add the caveat in a text box under it: *the mild decline in later cohorts is at
least partly an artefact of how the simulated data was generated and should not
be read as a retention trend until real data replaces it.* See README.

**Right 5 — Repeat rate by first-order type**, bar from `repeat_by_first_order`.

This chart shows **no meaningful difference** — roughly 34% either way. It stays
on the report anyway. The question "do cake buyers stick around better than
pastry buyers?" is the obvious one to ask, and a report that silently omits the
answer invites someone to assume it.

**Bottom, full width — Customer segment table:** segment, customers, orders,
`[Revenue]`, `[Avg Lifetime Spend]`, with data bars on revenue only.

---

## Accessibility checklist

- [ ] Legend present on every multi-series visual; the largest four also direct-labelled.
- [ ] No meaning by colour alone — deltas pair arrow with colour.
- [ ] Tab order set per page (**View → Selection → Tab order**).
- [ ] Alt text on every visual.
- [ ] "Show as table" verified on each visual.
- [ ] Tested at 100% and 150% zoom.
