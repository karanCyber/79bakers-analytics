# 79 Baker's — what I'd change, and why

**18 months · 52,311 orders · ₹3.32 crore · four outlets**

Read this first: **the orders in this analysis are simulated.** The product
range, prices, outlets and the BIRTHDAY25 offer are real, taken from the live
site. The order history is not — the shop has no order database to export, so
one was built. What follows is therefore a demonstration of what this analytics
layer would tell the owner once real data flows into it, and the last section is
honest about which conclusions survive that caveat and which do not.

---

## 1. The birthday discount is the most expensive thing in the business

**₹17.1 lakh given away in 18 months — 5.1% of everything the shop billed.**

BIRTHDAY25 takes 25% off any cake order above ₹1,000. Of the 10,505 orders that
qualified, **37.6% used it.** The average qualifying order bills ₹1,729 and the
discounted ones realise ₹1,304.

The problem is not the discount. It is that it is applied to orders that were
going to happen anyway. Nearly two-thirds of eligible customers paid full price
for the same cakes in the same weeks, which says the offer is not what brought
them in.

**What I'd change:** make the code do work it is not currently doing.

- Restrict it to Monday–Thursday. The shop already sells out its evening peak at
  the weekend; discounting the busiest three hours of Saturday buys nothing.
- Or make it conditional on something the shop wants: a phone number captured,
  a pre-order placed 48 hours ahead, a second cake on the same order.

Halving the leakage on weekend orders alone is worth roughly **₹4–5 lakh a
year** and costs nothing to try — it is a change to one rule.

---

## 2. Trade is far more concentrated than it feels from behind the counter

**44% of revenue arrives between 7pm and 10pm. 43% arrives on Saturday and
Sunday.** The busiest single hour of the week is Sunday 7pm.

This has two consequences that pull in opposite directions, and both are worth
acting on:

**Staff the peak properly.** Three hours a day carry nearly half the money. Any
queue in that window is not a small inconvenience — it is the shop turning away
its highest-value trade at the exact moment it is most likely to happen.

**Stop trying to fix the mornings with discounts.** 09:00–12:00 is 7.5% of
revenue. That is what a bakery morning looks like; it is not a problem to be
solved with a price cut. If the morning is to be used, use it for production and
pre-order collection, not for chasing walk-ins who are not there.

---

## 3. You cannot see who half your customers are

**27% of all orders have no customer attached to them — ₹71.7 lakh of revenue
that cannot be tied to anybody.** At the counter it is worse: **45% of walk-in
orders are anonymous.**

Everything in the retention section of the dashboard describes the other 73%. It
is not that retention is bad; it is that for a large slice of the business it is
simply unmeasurable. And walk-in is the largest channel.

**What I'd change:** capture a phone number at the counter, once, on the orders
where it is easy — every cake order and every bill above ₹500. Not all of them;
the ones worth attributing.

This is the recommendation with the least immediate payoff and the highest value
over time. Every other question the owner will want to ask next — is the loyalty
push working, is the new outlet building a base or just serving passers-by, do
festival buyers ever come back — needs this data and cannot be answered
retrospectively. **The cost of not doing it is only visible a year later.**

---

## 4. Two more things the numbers say

**The best sellers by volume and by money are different lists.** Chocolate Pastry
is the **#1 product by units and #12 by revenue**. Ferrero Rocher is **#1 by
revenue and #20 by units**. Volume tells you what to bake; revenue tells you what
to promote. A single "best sellers" report answers one of those and quietly hides
the other.

**Kanjurmarg is being ranked unfairly.** It is last on total revenue — because it
has been open 319 days against the others' 546. On revenue per trading day it is
₹12,063 against Ghatkopar Outlet 1's ₹23,207, which is a fair gap for a new shop
still building a local base, not the failure the ranking implies. Any comparison
across outlets on this report uses per-trading-day figures for that reason.

---

## What holds, and what doesn't

Being straight about this matters more than the recommendations do.

**Findings 1, 2 and 3 are structural.** They come from *how the data is shaped* —
that a discount rule is applied to already-converting orders, that trade
concentrates in a few hours, that walk-in trade goes unattributed. Those patterns
hold for any bakery of this type, and the recommendations follow from the
mechanics rather than from the specific numbers. The exact rupee figures would
change with real data; the direction would not.

**The precise magnitudes are simulated and should not be quoted.** ₹17.1 lakh of
discount leakage is what the simulator produced from a 38% take-up assumption. If
real take-up is 15%, the number is a third of that — still worth fixing, but a
different priority.

**One thing should not be read at all yet.** The cohort table shows first-month
retention drifting from about 13% down to 8% across the 18 months. That drift is
at least partly an artefact of how customers are sampled in the simulator, not a
finding. It is flagged on the dashboard for the same reason it is flagged here:
it looks exactly like a retention problem, and treating it as one would send
someone chasing a trend that does not exist.

**The single highest-value next step is not another analysis.** It is capturing
phone numbers at the counter, so that in six months these questions can be
answered with the shop's own data instead of a model of it.
