"""Export the star schema and analysis tables as CSVs for Power BI.

    python src/03_export_powerbi.py

Load order in Power BI Desktop — Get Data > Text/CSV from data/processed:
dimensions first, then facts, then the analysis tables. Relationships and
measures are in powerbi/MEASURES.md.
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "bakery.duckdb"
OUT = ROOT / "data" / "processed"

EXPORTS = {
    "dim_date": "SELECT * FROM dim_date ORDER BY date_key",
    "dim_time": "SELECT * FROM dim_time ORDER BY hour_key",
    "dim_product": "SELECT * FROM dim_product ORDER BY product_key",
    "dim_customer": "SELECT * FROM dim_customer ORDER BY customer_key",
    "dim_outlet": "SELECT * FROM dim_outlet ORDER BY outlet_key",
    "fact_orders": "SELECT * FROM fact_orders",
    "fact_order_items": "SELECT * FROM fact_order_items",
    "kpi_summary": "SELECT * FROM kpi_summary",
    "aov_by_dimension": "SELECT * FROM aov_by_dimension ORDER BY dimension, revenue DESC",
    "aov_monthly": "SELECT * FROM aov_monthly ORDER BY month_start",
    "product_performance": "SELECT * FROM product_performance ORDER BY revenue_rank",
    "repeat_summary": "SELECT * FROM repeat_summary",
    "repeat_by_first_order": "SELECT * FROM repeat_by_first_order",
    "cohort_retention": "SELECT * FROM cohort_retention ORDER BY cohort_month, month_offset",
    "demand_by_hour": "SELECT * FROM demand_by_hour",
    "demand_daily": "SELECT * FROM demand_daily ORDER BY date_key",
    "discount_analysis": "SELECT * FROM discount_analysis",
    "discount_monthly": "SELECT * FROM discount_monthly ORDER BY month_start",
    "outlet_performance": "SELECT * FROM outlet_performance",
    "dq_audit": "SELECT * FROM dq_audit",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)

    for name, sql in EXPORTS.items():
        path = OUT / f"{name}.csv"
        con.execute(f"COPY ({sql}) TO '{path.as_posix()}' (HEADER, DELIMITER ',')")
        rows = con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]
        print(f"  {name:<24} {rows:>9,} rows")

    con.close()
    print(f"\nexported to {OUT}")


if __name__ == "__main__":
    main()
