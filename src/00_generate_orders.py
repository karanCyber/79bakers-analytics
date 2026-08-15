"""Generate a simulated order ledger for 79 Baker's.

WHAT THIS IS
------------
79 Baker's is a real bakery — four outlets across Ghatkopar East, Vikhroli East
and Kanjurmarg East in Mumbai — and the product range, prices, outlet list and
the BIRTHDAY25 promotion below are taken from the live site at 79bakers.in. The
*orders* are not real. The shop has no order database to export, so this script
simulates one.

Everything the simulator assumes is written down here in the open, because an
analysis that "discovers" its own generator is worthless if the assumptions are
hidden. The report separates what the analytics layer genuinely measures from
what was baked in, and README.md lists what to instrument on the real site to
replace this file with actual data.

Deliberately included, because real bakery data has them and an analytics layer
that cannot cope with them is not finished:

  * ~45% of counter orders have no phone number captured, so retention is
    unmeasurable for nearly half the book;
  * the BIRTHDAY25 code is applied generously and quietly costs real margin;
  * the Kanjurmarg outlet opens mid-series, so naive year-on-year comparisons
    break;
  * festival demand arrives as a multi-day ramp, not a single spike;
  * about 2% of pre-orders are cancelled.

    python src/00_generate_orders.py
"""

from datetime import date, datetime, time, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw"

SEED = 79
START = date(2025, 2, 1)
END = date(2026, 7, 31)

rng = np.random.default_rng(SEED)


# ---------------------------------------------------------------------------
# Reference data — real, from 79bakers.in
# ---------------------------------------------------------------------------

OUTLETS = [
    # code, name, area, share of demand, opening date
    ("GHE1", "Ghatkopar East - Outlet 1", "Ghatkopar East", 0.36, date(2025, 2, 1)),
    ("GHE2", "Ghatkopar East - Outlet 2", "Ghatkopar East", 0.24, date(2025, 2, 1)),
    ("VKE1", "Vikhroli East - Outlet 1", "Vikhroli East", 0.23, date(2025, 2, 1)),
    # The newest outlet opens mid-series. Any YoY comparison that ignores this
    # will read the opening as organic growth.
    ("KJE1", "Kanjurmarg East - New Outlet", "Kanjurmarg East", 0.17, date(2025, 9, 15)),
]

# Celebration cakes: site price is taken as the 500g price; larger weights scale
# linearly from it. Popularity weights are the simulator's assumption, loosely
# shaped by the ratings shown on the site.
CAKES = [
    # name, price_500g, popularity, is_premium
    ("Pineapple Delight", 450, 1.00, False),
    ("Strawberry Pineapple", 500, 0.85, False),
    ("Chocolate Butterscotch", 550, 1.25, False),
    ("Swiss Marble", 600, 0.80, False),
    ("Chocolate Walnut", 600, 0.75, False),
    ("Oreo Cake", 600, 1.10, False),
    ("Blueberry Delight", 650, 0.55, False),
    ("Hazelnut Almond", 700, 0.60, True),
    ("Gulab Jamun", 700, 0.70, True),
    ("Roasted Almond", 700, 0.45, True),
    ("Rasmalai", 750, 0.80, True),
    ("Rose Falooda", 750, 0.40, True),
    ("Kesar Pista", 800, 0.50, True),
    ("Kaju Katli Cake", 800, 0.55, True),
    ("Ferrero Rocher", 900, 0.95, True),
]

# Counter items. Prices are typical Mumbai neighbourhood-bakery levels in the
# range the site quotes ("pastries from ₹39").
COUNTER_ITEMS = [
    # name, category, price, popularity
    ("Chocolate Pastry", "Pastries", 60, 1.40),
    ("Pineapple Pastry", "Pastries", 55, 1.10),
    ("Butterscotch Pastry", "Pastries", 60, 1.05),
    ("Red Velvet Pastry", "Pastries", 80, 0.75),
    ("Rasmalai Pastry", "Pastries", 80, 0.70),
    ("Dutch Truffle Slice", "Pastries", 90, 0.85),
    ("Chocolate Mousse", "Mousse", 90, 0.80),
    ("Strawberry Mousse", "Mousse", 90, 0.60),
    ("Blackcurrant Mousse", "Mousse", 95, 0.45),
    ("Choco Chip Mousse", "Mousse", 95, 0.50),
    ("Vanilla Cupcake", "Cupcakes", 45, 0.65),
    ("Chocolate Cupcake", "Cupcakes", 50, 0.90),
    ("Red Velvet Cupcake", "Cupcakes", 60, 0.55),
    ("Chocolate Brownie", "Bakes & Treats", 70, 0.95),
    ("Chocolate Truffle Jar", "Bakes & Treats", 120, 0.40),
    ("Butter Cookies 250g", "Bakes & Treats", 150, 0.35),
]

WEIGHTS_KG = [0.5, 1.0, 1.5, 2.0]
WEIGHT_PROBS = [0.44, 0.41, 0.10, 0.05]

CHANNELS = ["Walk-in", "WhatsApp", "Phone", "Website"]
# Website share grows over the series at the expense of phone — the shift the
# owner would want to see and could not see without this layer.
CHANNEL_START = np.array([0.60, 0.19, 0.16, 0.05])
CHANNEL_END = np.array([0.53, 0.21, 0.11, 0.15])


# ---------------------------------------------------------------------------
# Demand shape
# ---------------------------------------------------------------------------

BASE_ORDERS_PER_DAY = 78
ANNUAL_GROWTH = 0.14

# Monday=0. Saturday and Sunday carry the celebration trade.
DOW_FACTOR = np.array([0.84, 0.83, 0.88, 0.95, 1.16, 1.48, 1.52])

# Approximate Indian festival dates for 2025-26. Dates that move with the lunar
# calendar are approximate by a day or two; the shape of the demand ramp matters
# more here than the exact date, and the report does not lean on any single one.
FESTIVALS = [
    ("Valentine's Day", date(2025, 2, 14), 2, 2.6),
    ("Holi", date(2025, 3, 14), 1, 1.5),
    ("Mother's Day", date(2025, 5, 11), 2, 1.9),
    ("Father's Day", date(2025, 6, 15), 1, 1.4),
    ("Friendship Day", date(2025, 8, 3), 1, 1.5),
    ("Raksha Bandhan", date(2025, 8, 9), 2, 1.8),
    ("Ganesh Chaturthi", date(2025, 8, 27), 3, 2.1),
    ("Dussehra", date(2025, 10, 2), 2, 1.6),
    ("Diwali", date(2025, 10, 20), 4, 2.8),
    ("Christmas", date(2025, 12, 25), 4, 2.4),
    ("New Year's Eve", date(2025, 12, 31), 2, 2.5),
    ("Valentine's Day", date(2026, 2, 14), 2, 2.7),
    ("Holi", date(2026, 3, 4), 1, 1.5),
    ("Mother's Day", date(2026, 5, 10), 2, 2.0),
    ("Father's Day", date(2026, 6, 21), 1, 1.4),
]


def seasonal_multiplier(day: date) -> tuple[float, str]:
    """Festival ramp, wedding season, and the Mumbai monsoon dip."""
    multiplier = 1.0
    label = "Ordinary day"

    for name, festival_day, ramp_days, peak in FESTIVALS:
        delta = (festival_day - day).days
        if 0 <= delta <= ramp_days:
            # Orders build toward the festival rather than landing all on it —
            # cakes get collected the day before as often as on the day.
            strength = peak - (peak - 1.0) * (delta / (ramp_days + 1))
            if strength > multiplier:
                multiplier, label = strength, name

    # Nov-Feb wedding and party season.
    if day.month in (11, 12, 1, 2):
        multiplier *= 1.12
    # Mumbai monsoon: walk-in trade drops, pre-orders hold up.
    if day.month in (6, 7):
        multiplier *= 0.87

    return multiplier, label


def daily_order_count(day: date, day_index: int) -> tuple[int, str, float]:
    growth = (1 + ANNUAL_GROWTH) ** (day_index / 365)
    season, label = seasonal_multiplier(day)
    n_open = sum(1 for *_, opened in OUTLETS if day >= opened)
    outlet_factor = sum(share for _, _, _, share, opened in OUTLETS if day >= opened)

    expected = BASE_ORDERS_PER_DAY * DOW_FACTOR[day.weekday()] * growth * season * outlet_factor

    # Negative binomial rather than Poisson: real daily counts are overdispersed,
    # and a Poisson series would make the business look more predictable than
    # any bakery is.
    dispersion = 18.0
    p = dispersion / (dispersion + expected)
    count = int(rng.negative_binomial(dispersion, p))
    return max(count, 5), label, season


def order_hour(day: date, is_cake: bool) -> time:
    """Bimodal trading day: a lunchtime bump and a much larger evening peak.

    Cake collections skew later still — people pick up on the way home to the
    celebration.
    """
    weekend = day.weekday() >= 5
    # Hours 09:00-22:00 — the shop closes at 23:00, so 22 is the last slot.
    if is_cake:
        weights = np.array([1, 1, 2, 3, 4, 4, 5, 7, 9, 14, 18, 16, 11, 5])
    elif weekend:
        weights = np.array([2, 4, 6, 7, 7, 6, 6, 7, 9, 12, 15, 14, 10, 4])
    else:
        weights = np.array([2, 5, 8, 6, 4, 3, 3, 4, 6, 10, 16, 17, 12, 5])

    hours = np.arange(9, 23)
    hour = int(rng.choice(hours, p=weights / weights.sum()))
    return time(hour, int(rng.integers(0, 60)))


# ---------------------------------------------------------------------------
# Customers
# ---------------------------------------------------------------------------

class CustomerPool:
    """Repeat business as a growing pool with heterogeneous loyalty.

    Each customer carries a gamma-distributed propensity, so the repeat
    distribution comes out long-tailed the way real ones do rather than every
    customer returning at the same rate.
    """

    RETURNING_CHANCE = 0.44
    # Recency half-life. Weighting on days since LAST order rather than days
    # since FIRST is the fix for a subtle and expensive bug: with a first-seen
    # decay, the active pool grew without bound all series, each individual
    # customer's chance of being picked fell as the shop got busier, and the
    # cohort table showed first-month retention sliding from 33% to 6%. That
    # looked exactly like a retention crisis and was purely an artefact of the
    # sampling. Decaying on last-seen lets returning customers stay active and
    # dormant ones fade, so the active pool reaches a steady state and cohorts
    # become comparable to each other.
    RECENCY_SCALE = 150.0

    def __init__(self) -> None:
        self.ids: list[int] = []
        self.propensity: list[float] = []
        self.home_outlet: list[str] = []
        self.first_seen: list[date] = []
        self.last_seen: list[date] = []
        self.next_id = 1000

    def seed_existing_base(self, n: int, start: date, outlet_codes: list[str]) -> None:
        """Give the shop the customers it already had on day one.

        Without this the pool fills from zero and the first few months' cohorts
        get sampled out of a tiny pool, showing 32% first-month retention
        against a steady state near 10%. That transient is an artefact of
        starting the simulation, not of anything a bakery does, and it is the
        kind of thing that gets written up as "our retention is collapsing".
        """
        for _ in range(n):
            self.next_id += 1
            self.ids.append(self.next_id)
            self.propensity.append(float(rng.gamma(shape=1.6, scale=1.0)))
            self.home_outlet.append(str(rng.choice(outlet_codes)))
            self.first_seen.append(start - timedelta(days=int(rng.integers(30, 730))))
            # Staggered so the pool starts already spread across the recency
            # decay rather than all-fresh.
            self.last_seen.append(start - timedelta(days=int(rng.exponential(90)) + 1))

    def pick_or_create(self, day: date, outlet: str) -> int:
        if self.ids and rng.random() < self.RETURNING_CHANCE:
            weights = np.asarray(self.propensity, dtype=float)
            # Customers mostly return to the outlet they know.
            same_outlet = np.array([o == outlet for o in self.home_outlet], dtype=float)
            weights = weights * (0.25 + 0.75 * same_outlet)
            recency = np.array([(day - s).days for s in self.last_seen], dtype=float)
            weights = weights * np.exp(-recency / self.RECENCY_SCALE)
            total = weights.sum()
            if total > 0:
                position = int(rng.choice(len(self.ids), p=weights / total))
                self.last_seen[position] = day
                return self.ids[position]

        self.next_id += 1
        self.ids.append(self.next_id)
        self.propensity.append(float(rng.gamma(shape=1.6, scale=1.0)))
        self.home_outlet.append(outlet)
        self.first_seen.append(day)
        self.last_seen.append(day)
        return self.next_id

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame({
            "customer_id": self.ids,
            "home_outlet_code": self.home_outlet,
            "first_seen_date": self.first_seen,
        })


# ---------------------------------------------------------------------------
# Order construction
# ---------------------------------------------------------------------------

def build_catalogue() -> pd.DataFrame:
    rows = []
    for i, (name, price, popularity, premium) in enumerate(CAKES, start=1):
        rows.append({
            "product_id": f"CAKE{i:03d}", "product_name": name,
            "category": "Celebration Cakes",
            "base_price": price, "popularity": popularity,
            "is_premium": premium, "is_cake": True,
        })
    for i, (name, category, price, popularity) in enumerate(COUNTER_ITEMS, start=1):
        rows.append({
            "product_id": f"CNTR{i:03d}", "product_name": name,
            "category": category,
            "base_price": price, "popularity": popularity,
            "is_premium": False, "is_cake": False,
        })
    return pd.DataFrame(rows)


def channel_mix(day_index: int, total_days: int) -> np.ndarray:
    t = day_index / max(total_days - 1, 1)
    mix = CHANNEL_START * (1 - t) + CHANNEL_END * t
    return mix / mix.sum()


def generate() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    catalogue = build_catalogue()
    cakes = catalogue[catalogue["is_cake"]].reset_index(drop=True)
    counter = catalogue[~catalogue["is_cake"]].reset_index(drop=True)
    cake_p = cakes["popularity"].to_numpy() / cakes["popularity"].sum()
    counter_p = counter["popularity"].to_numpy() / counter["popularity"].sum()

    pool = CustomerPool()
    pool.seed_existing_base(
        6000, START, [code for code, _, _, _, opened in OUTLETS if opened <= START]
    )
    orders, items = [], []
    order_seq = 0

    all_days = pd.date_range(START, END, freq="D").date
    total_days = len(all_days)

    open_outlets_cache: dict[date, tuple[list[str], np.ndarray]] = {}

    for day_index, day in enumerate(all_days):
        count, festival, season = daily_order_count(day, day_index)

        if day not in open_outlets_cache:
            live = [(code, share) for code, _, _, share, opened in OUTLETS if day >= opened]
            codes = [c for c, _ in live]
            shares = np.array([s for _, s in live], dtype=float)
            open_outlets_cache[day] = (codes, shares / shares.sum())
        outlet_codes, outlet_probs = open_outlets_cache[day]

        mix = channel_mix(day_index, total_days)

        for _ in range(count):
            order_seq += 1
            order_id = f"ORD{order_seq:06d}"
            outlet = str(rng.choice(outlet_codes, p=outlet_probs))
            channel = str(rng.choice(CHANNELS, p=mix))

            # Celebration cakes are a larger share of trade at weekends and
            # festivals, and of anything ordered ahead rather than walked in.
            cake_chance = 0.13 * (1.40 if day.weekday() >= 5 else 1.0)
            cake_chance *= 1.0 + 0.45 * (season - 1.0)
            if channel != "Walk-in":
                # Almost nobody phones ahead for a single pastry.
                cake_chance = min(0.85, cake_chance * 3.2)
            is_cake_order = rng.random() < min(cake_chance, 0.9)

            when = datetime.combine(day, order_hour(day, is_cake_order))

            # Identity capture is the weak point of counter trade: no phone
            # number, no way to attribute the order to anyone.
            if channel == "Walk-in":
                identified = rng.random() < 0.55
            else:
                identified = rng.random() < 0.97
            customer_id = pool.pick_or_create(day, outlet) if identified else None

            order_lines = []
            if is_cake_order:
                idx = int(rng.choice(len(cakes), p=cake_p))
                cake = cakes.iloc[idx]
                weight = float(rng.choice(WEIGHTS_KG, p=WEIGHT_PROBS))
                # Eggless is a large share of the Mumbai market, and carries a
                # small premium.
                eggless = rng.random() < 0.46
                custom = rng.random() < 0.22
                unit_price = cake["base_price"] * (weight / 0.5)
                if eggless:
                    unit_price *= 1.10
                custom_charge = float(rng.choice([150, 250, 400, 600])) if custom else 0.0
                order_lines.append({
                    "order_id": order_id, "product_id": cake["product_id"],
                    "quantity": 1, "weight_kg": weight,
                    "is_eggless": eggless, "is_custom_design": custom,
                    "unit_price": round(unit_price + custom_charge, 2),
                })
                # Add-ons attached to a cake order.
                for _ in range(int(rng.choice([0, 1, 2], p=[0.55, 0.32, 0.13]))):
                    j = int(rng.choice(len(counter), p=counter_p))
                    item = counter.iloc[j]
                    qty = int(rng.choice([1, 2, 4, 6], p=[0.45, 0.30, 0.17, 0.08]))
                    order_lines.append({
                        "order_id": order_id, "product_id": item["product_id"],
                        "quantity": qty, "weight_kg": None,
                        "is_eggless": rng.random() < 0.46, "is_custom_design": False,
                        "unit_price": float(item["base_price"]),
                    })
            else:
                n_lines = int(rng.choice([1, 2, 3, 4], p=[0.42, 0.31, 0.18, 0.09]))
                chosen = rng.choice(len(counter), size=n_lines, replace=False, p=counter_p)
                for j in chosen:
                    item = counter.iloc[int(j)]
                    qty = int(rng.choice([1, 2, 3, 4, 6], p=[0.38, 0.28, 0.15, 0.12, 0.07]))
                    order_lines.append({
                        "order_id": order_id, "product_id": item["product_id"],
                        "quantity": qty, "weight_kg": None,
                        "is_eggless": rng.random() < 0.46, "is_custom_design": False,
                        "unit_price": float(item["base_price"]),
                    })

            subtotal = sum(line["quantity"] * line["unit_price"] for line in order_lines)

            # BIRTHDAY25 — the live promotion: 25% off cake orders above ₹1,000.
            # Applied liberally, as counter staff do when a code exists and
            # nobody is watching the margin.
            eligible = is_cake_order and subtotal > 1000
            used_code = eligible and rng.random() < 0.38
            discount = round(subtotal * 0.25, 2) if used_code else 0.0

            delivery = channel != "Walk-in" and rng.random() < 0.62
            delivery_fee = 0.0
            if delivery:
                delivery_fee = 0.0 if subtotal >= 1500 else 40.0

            cancelled = (channel != "Walk-in") and rng.random() < 0.021

            orders.append({
                "order_id": order_id,
                "order_datetime": when,
                "outlet_code": outlet,
                "customer_id": customer_id,
                "channel": channel,
                "fulfilment": "Delivery" if delivery else "Pickup",
                "is_cake_order": is_cake_order,
                "discount_code": "BIRTHDAY25" if used_code else None,
                "subtotal": round(subtotal, 2),
                "discount_amount": discount,
                "delivery_fee": delivery_fee,
                "order_total": round(subtotal - discount + delivery_fee, 2),
                "status": "Cancelled" if cancelled else "Completed",
            })
            items.extend(order_lines)

    orders_df = pd.DataFrame(orders)
    items_df = pd.DataFrame(items)
    outlets_df = pd.DataFrame(
        [{"outlet_code": c, "outlet_name": n, "area": a, "opened_date": o}
         for c, n, a, _, o in OUTLETS]
    )

    catalogue.drop(columns=["popularity"]).to_csv(OUT / "products.csv", index=False)
    outlets_df.to_csv(OUT / "outlets.csv", index=False)
    pool.to_frame().to_csv(OUT / "customers.csv", index=False)
    orders_df.to_csv(OUT / "orders.csv", index=False)
    items_df.to_csv(OUT / "order_items.csv", index=False)

    completed = orders_df[orders_df["status"] == "Completed"]
    print(f"period            {START} to {END} ({total_days} days)")
    print(f"orders            {len(orders_df):,} ({len(completed):,} completed)")
    print(f"order lines       {len(items_df):,}")
    print(f"customers         {len(pool.ids):,}")
    print(f"revenue           Rs {completed['order_total'].sum():,.0f}")
    print(f"avg order value   Rs {completed['order_total'].mean():,.0f}")
    print(f"identified orders {completed['customer_id'].notna().mean():.1%}")
    print(f"discount given    Rs {completed['discount_amount'].sum():,.0f}")
    print(f"\nwritten to {OUT}")


if __name__ == "__main__":
    generate()
