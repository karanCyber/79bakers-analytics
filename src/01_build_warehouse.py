"""Run the SQL layer in order and persist a DuckDB warehouse.

    python src/01_build_warehouse.py

Rebuilds bakery.duckdb from scratch each run; every script is CREATE OR REPLACE,
so the build is idempotent.
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "bakery.duckdb"
SQL_DIR = ROOT / "sql"

SCRIPTS = ["01_staging.sql", "02_star_schema.sql", "03_analytics.sql"]


def main() -> None:
    if not (RAW / "orders.csv").exists():
        raise SystemExit(f"missing {RAW / 'orders.csv'} — run src/00_generate_orders.py first")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    con = duckdb.connect(str(DB_PATH))
    for script in SCRIPTS:
        sql = (SQL_DIR / script).read_text(encoding="utf-8").replace("{{RAW}}", RAW.as_posix())
        print(f"-- running {script}")
        con.execute(sql)

    def show(title: str, sql: str, transpose: bool = False) -> None:
        print(f"\n=== {title} ===")
        df = con.execute(sql).df()
        if transpose:
            df = df.T
            df.columns = ["value"]
            print(df.to_string())
        else:
            print(df.to_string(index=False))

    show("data quality", "SELECT * FROM dq_audit", transpose=True)
    show("headline KPIs", "SELECT * FROM kpi_summary", transpose=True)
    show("repeat purchase", "SELECT * FROM repeat_summary", transpose=True)
    show("AOV by dimension", """
        SELECT dimension, value, orders, aov, median_order
        FROM aov_by_dimension ORDER BY dimension, revenue DESC
    """)
    show("outlets", """
        SELECT outlet_name, orders, revenue, aov, trading_days, orders_per_day, revenue_per_day
        FROM outlet_performance
    """)

    con.close()
    print(f"\nwarehouse written to {DB_PATH}")


if __name__ == "__main__":
    main()
