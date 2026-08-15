"""The four questions in the brief, answered and drawn.

Average order value · best sellers · repeat-purchase rate · peak ordering times,
plus the two things the numbers turn up on the way through: discount leakage and
the identity-capture gap.

    python src/02_analysis.py
"""

from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

import viz_style as vs

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "bakery.duckdb"
OUT = ROOT / "outputs"
PROCESSED = ROOT / "data" / "processed"

DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def ramp():
    return LinearSegmentedColormap.from_list("seq_blue", vs.SEQUENTIAL)


# ---------------------------------------------------------------------------
# 1. Peak ordering times
# ---------------------------------------------------------------------------

def chart_hour_heatmap(con) -> pd.DataFrame:
    df = con.execute("""
        SELECT day_name, hour_key, sum(orders) AS orders
        FROM demand_by_hour GROUP BY 1, 2
    """).df()
    grid = (df.pivot(index="day_name", columns="hour_key", values="orders")
              .reindex(DAY_ORDER).fillna(0))

    fig, ax = plt.subplots(figsize=(11, 4.4))
    im = ax.imshow(grid.values, cmap=ramp(), aspect="auto")
    ax.set_xticks(range(len(grid.columns)), [f"{h:02d}" for h in grid.columns])
    ax.set_yticks(range(len(grid.index)), grid.index)

    busiest = np.unravel_index(np.argmax(grid.values), grid.values.shape)
    ax.add_patch(plt.Rectangle((busiest[1] - 0.5, busiest[0] - 0.5), 1, 1,
                               fill=False, edgecolor=vs.INK, linewidth=2))
    ax.annotate(f"busiest hour: {grid.index[busiest[0]]} {grid.columns[busiest[1]]:02d}:00",
                xy=(busiest[1], busiest[0]), xytext=(0, -26),
                textcoords="offset points", ha="center", fontsize=9, color=vs.INK)

    ax.set_title("Trade is concentrated in three hours a day, two days a week")
    vs.subtitle(ax, "Orders by hour and weekday across all four outlets, Feb 2025 - Jul 2026")
    ax.set_xlabel("Hour of day")
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Orders")
    vs.save(fig, OUT / "01_peak_hours_heatmap.png")
    return grid


def chart_day_part(con) -> None:
    df = con.execute("""
        SELECT day_part, sum(orders) AS orders, sum(revenue) AS revenue,
               sum(revenue) / sum(orders) AS aov
        FROM demand_by_hour GROUP BY 1
    """).df()
    order = ["Morning (09-12)", "Afternoon (12-16)", "Early evening (16-19)",
             "Evening peak (19-22)", "Closing hour (22-23)"]
    df = df.set_index("day_part").reindex(order).dropna().reset_index()
    peak_share = df.loc[df["day_part"] == "Evening peak (19-22)", "revenue"].iloc[0] \
        / df["revenue"].sum()

    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.bar(df["day_part"], df["revenue"], color=vs.SERIES[0], width=0.68)
    total = df["revenue"].sum()
    for bar, revenue, aov in zip(bars, df["revenue"], df["aov"]):
        ax.annotate(f"{vs.inr(revenue)}\n{revenue / total:.0%} · {vs.inr(aov)} AOV",
                    xy=(bar.get_x() + bar.get_width() / 2, revenue),
                    xytext=(0, 5), textcoords="offset points", ha="center",
                    fontsize=8.5, color=vs.INK_SECONDARY)
    # Title states the measured figure rather than a remembered one.
    ax.set_title(f"{peak_share:.0%} of revenue arrives in the three hours from 7pm")
    vs.subtitle(ax, "Revenue by day part, all outlets")
    ax.set_ylabel("Revenue")
    ax.set_ylim(0, df["revenue"].max() * 1.28)
    vs.money_axis(ax)
    plt.setp(ax.get_xticklabels(), rotation=12, ha="right")
    vs.save(fig, OUT / "02_revenue_by_day_part.png")


# ---------------------------------------------------------------------------
# 2. Average order value
# ---------------------------------------------------------------------------

def chart_aov(con) -> None:
    df = con.execute("""
        SELECT dimension, value, orders, aov, median_order
        FROM aov_by_dimension
        WHERE dimension IN ('Channel', 'Order type', 'Fulfilment')
        ORDER BY aov
    """).df()
    labels = [f"{row['value']}  ({row['dimension'].lower()})" for _, row in df.iterrows()]

    fig, ax = plt.subplots(figsize=(9.4, 5))
    y = np.arange(len(df))
    ax.barh(y - 0.19, df["aov"], height=0.34, color=vs.SERIES[0], label="Mean order value")
    ax.barh(y + 0.19, df["median_order"], height=0.34, color=vs.SERIES[1],
            label="Median order value")
    ax.set_yticks(y, labels)
    for i, (mean, median) in enumerate(zip(df["aov"], df["median_order"])):
        ax.annotate(vs.inr(mean), xy=(mean, i - 0.19), xytext=(5, 0),
                    textcoords="offset points", va="center", fontsize=8.5,
                    color=vs.INK_SECONDARY)
        ax.annotate(vs.inr(median), xy=(median, i + 0.19), xytext=(5, 0),
                    textcoords="offset points", va="center", fontsize=8.5,
                    color=vs.INK_SECONDARY)

    ax.set_title("A pre-ordered cake is worth nearly four counter visits")
    vs.subtitle(ax, "Order value by how the order arrives and what is in it")
    ax.set_xlabel("Order value")
    ax.set_xlim(0, df["aov"].max() * 1.25)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    vs.money_axis(ax, "x")
    ax.legend(loc="lower right")
    vs.save(fig, OUT / "03_aov_by_dimension.png")


# ---------------------------------------------------------------------------
# 3. Best sellers
# ---------------------------------------------------------------------------

def chart_best_sellers(con) -> pd.DataFrame:
    df = con.execute("""
        SELECT product_name, category, units, revenue, units_rank, revenue_rank
        FROM product_performance ORDER BY revenue DESC
    """).df()
    top = df.head(12).iloc[::-1]

    fig, ax = plt.subplots(figsize=(9.6, 5.4))
    bars = ax.barh(top["product_name"], top["revenue"], color=vs.SERIES[0], height=0.66)
    for bar, revenue, u_rank in zip(bars, top["revenue"], top["units_rank"]):
        ax.annotate(f"{vs.inr(revenue)}   ·   #{int(u_rank)} by units",
                    xy=(revenue, bar.get_y() + bar.get_height() / 2),
                    xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=8.5, color=vs.INK_SECONDARY)
    ax.set_title("The top sellers by money are not the top sellers by volume")
    vs.subtitle(ax, "Revenue by product, twelve largest, with each one's rank by units sold")
    ax.set_xlabel("Revenue")
    ax.set_xlim(0, top["revenue"].max() * 1.45)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    vs.money_axis(ax, "x")
    vs.save(fig, OUT / "04_best_sellers.png")
    return df


# ---------------------------------------------------------------------------
# 4. Repeat purchase
# ---------------------------------------------------------------------------

def chart_cohorts(con) -> None:
    df = con.execute("""
        SELECT cohort_month, cohort_size, month_offset, retention_pct
        FROM cohort_retention WHERE month_offset > 0
    """).df()
    df["cohort_month"] = pd.to_datetime(df["cohort_month"])
    grid = df.pivot(index="cohort_month", columns="month_offset", values="retention_pct")
    grid.index = grid.index.strftime("%b %Y")

    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    im = ax.imshow(grid.values, cmap=ramp(), aspect="auto", vmin=0,
                   vmax=np.nanpercentile(grid.values, 97))
    ax.set_xticks(range(len(grid.columns)), grid.columns)
    ax.set_yticks(range(len(grid.index)), grid.index)
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            value = grid.values[i, j]
            if not np.isnan(value):
                ax.text(j, i, f"{value:.0f}", ha="center", va="center", fontsize=7.5,
                        color=vs.INK if value < np.nanpercentile(grid.values, 70) else vs.SURFACE)
    ax.set_title("Retention settles at a low, flat rate after the first month")
    vs.subtitle(ax, "Percent of each month's new customers ordering again, by months since first order")
    ax.set_xlabel("Months since first order")
    ax.grid(False)
    fig.colorbar(im, ax=ax, shrink=0.75, label="Retention %")
    vs.save(fig, OUT / "05_cohort_retention.png")


def chart_repeat_by_first_order(con) -> pd.DataFrame:
    df = con.execute("""
        SELECT first_order_type,
               sum(customers)                                          AS customers,
               round(sum(customers * repeat_rate_pct) / sum(customers), 2) AS repeat_rate_pct,
               round(sum(customers * avg_lifetime_spend) / sum(customers), 2) AS avg_lifetime_spend
        FROM repeat_by_first_order GROUP BY 1 ORDER BY repeat_rate_pct DESC
    """).df()

    fig, ax = plt.subplots(figsize=(8.2, 4))
    bars = ax.barh(df["first_order_type"], df["repeat_rate_pct"],
                   color=vs.SERIES[0], height=0.5)
    for bar, rate, spend, n in zip(bars, df["repeat_rate_pct"],
                                   df["avg_lifetime_spend"], df["customers"]):
        ax.annotate(f"{rate:.0f}%   ·   {vs.inr(spend)} lifetime   ·   {n:,.0f} customers",
                    xy=(rate, bar.get_y() + bar.get_height() / 2), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9,
                    color=vs.INK_SECONDARY)
    ax.set_title("What someone buys first barely changes whether they come back")
    vs.subtitle(ax, "Repeat rate and lifetime spend by the type of a customer's first order")
    ax.set_xlabel("Repeat rate")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlim(0, df["repeat_rate_pct"].max() * 1.9)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    vs.save(fig, OUT / "06_repeat_by_first_order.png")
    return df


# ---------------------------------------------------------------------------
# What the numbers turn up: discounting, and the trading calendar
# ---------------------------------------------------------------------------

def chart_discount(con) -> None:
    df = con.execute("SELECT * FROM discount_monthly ORDER BY month_start").df()
    df["month_start"] = pd.to_datetime(df["month_start"])

    fig, ax = plt.subplots(figsize=(10, 4.4))
    ax.plot(df["month_start"], df["discount_given"], color=vs.SERIES[0])
    ax.fill_between(df["month_start"], 0, df["discount_given"],
                    color=vs.SERIES[0], alpha=0.12, linewidth=0)
    total = df["discount_given"].sum()
    # Placed in axes coordinates, clear of the series, rather than pinned to a
    # data point it would sit on top of.
    ax.text(0.015, 0.93, f"{vs.inr(total)} given away over 18 months",
            transform=ax.transAxes, fontsize=10, color=vs.INK, va="top")
    ax.set_title("BIRTHDAY25 costs more than it looks like on any single order")
    vs.subtitle(ax, "Monthly value of the 25% birthday-cake discount")
    ax.set_ylabel("Discount given")
    ax.set_ylim(0, df["discount_given"].max() * 1.15)
    vs.money_axis(ax, unit="L")
    vs.save(fig, OUT / "07_discount_leakage.png")


def chart_monthly_revenue(con) -> None:
    df = con.execute("SELECT * FROM aov_monthly ORDER BY month_start").df()
    df["month_start"] = pd.to_datetime(df["month_start"])

    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    ax.plot(df["month_start"], df["revenue"], color=vs.SERIES[0])
    # Labels are read off the data, not hardcoded — an earlier version asserted
    # the peak month was Diwali and was wrong once the series changed.
    peak = df.loc[df["revenue"].idxmax()]
    ax.annotate(f"peak · {peak['month_start']:%b %Y} · {vs.inr(peak['revenue'])}",
                xy=(peak["month_start"], peak["revenue"]), xytext=(-6, 12),
                textcoords="offset points", fontsize=9, color=vs.INK_SECONDARY, ha="right")
    trough = df.loc[df["revenue"].idxmin()]
    ax.annotate(f"low · {trough['month_start']:%b %Y} · {vs.inr(trough['revenue'])}",
                xy=(trough["month_start"], trough["revenue"]), xytext=(6, -16),
                textcoords="offset points", fontsize=9, color=vs.INK_SECONDARY)

    swing = peak["revenue"] / trough["revenue"]
    ax.set_title(f"Best month runs {swing:.1f}x the worst, and the calendar decides which")
    vs.subtitle(ax, "Monthly revenue, all outlets. Feb 2025 and Jul 2026 are complete months.")
    ax.set_ylabel("Revenue")
    ax.set_ylim(0)
    vs.money_axis(ax)
    vs.save(fig, OUT / "08_monthly_revenue.png")


def main() -> None:
    vs.apply_style()
    OUT.mkdir(exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)

    def report(title: str, sql: str) -> pd.DataFrame:
        df = con.execute(sql).df()
        print(f"\n=== {title} ===")
        print(df.to_string(index=False))
        return df

    report("headline", "SELECT * FROM kpi_summary").T.to_csv(PROCESSED / "kpi_summary.csv")
    report("repeat purchase", "SELECT * FROM repeat_summary")
    report("busiest hours", """
        SELECT day_name, hour_key, sum(orders) AS orders, round(sum(revenue)) AS revenue
        FROM demand_by_hour GROUP BY 1, 2 ORDER BY orders DESC LIMIT 8
    """)
    report("day part share", """
        SELECT day_part, sum(orders) AS orders,
               round(100.0 * sum(revenue) / (SELECT sum(revenue) FROM demand_by_hour), 1) AS revenue_pct
        FROM demand_by_hour GROUP BY 1 ORDER BY revenue_pct DESC
    """)
    report("top products by revenue", """
        SELECT product_name, category, units, revenue, units_rank
        FROM product_performance ORDER BY revenue DESC LIMIT 10
    """)
    report("top products by units", """
        SELECT product_name, category, units, revenue, revenue_rank
        FROM product_performance ORDER BY units DESC LIMIT 10
    """)
    report("discount", "SELECT * FROM discount_analysis")
    report("first-order effect", "SELECT * FROM repeat_by_first_order ORDER BY customers DESC LIMIT 8")
    report("outlets", """
        SELECT outlet_name, orders, revenue, aov, orders_per_day, revenue_per_day, unidentified_pct
        FROM outlet_performance
    """)

    chart_hour_heatmap(con)
    chart_day_part(con)
    chart_aov(con)
    chart_best_sellers(con)
    chart_cohorts(con)
    chart_repeat_by_first_order(con)
    chart_discount(con)
    chart_monthly_revenue(con)
    con.close()


if __name__ == "__main__":
    main()
