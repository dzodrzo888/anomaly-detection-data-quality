"""Phase 3 + 4: build the central table from the source services and freeze the clean reference.

    python -m dq.etl            # rebuilds warehouse.fact_order_items and warehouse.fact_order_items_clean
"""
from __future__ import annotations

import pandas as pd

from dq.config import PROCESSED_DIR, ROOT, TABLES_DIR
from dq.ingest import connect, ingest

SQL_DIR = ROOT / "sql" / "duckdb"


def run_sql_file(con, name: str) -> None:
    con.execute((SQL_DIR / name).read_text())


def reconciliation(con) -> pd.DataFrame:
    """Row-count reconciliation between sources and the central table (thesis table)."""
    return con.sql("""
        SELECT 'src_orders.order_items' AS stage, count(*) AS n_rows FROM src_orders.order_items
        UNION ALL SELECT 'warehouse.fact_order_items', count(*) FROM warehouse.fact_order_items
        UNION ALL SELECT 'warehouse.fact_order_items (rows lacking payment)',
                         count(*) FILTER (WHERE order_payment_value IS NULL) FROM warehouse.fact_order_items
        UNION ALL SELECT 'warehouse.fact_order_items (rows lacking category)',
                         count(*) FILTER (WHERE product_category IS NULL) FROM warehouse.fact_order_items
        UNION ALL SELECT 'warehouse.fact_order_items_clean', count(*) FROM warehouse.fact_order_items_clean
    """).df()


def removal_summary(con) -> pd.DataFrame:
    return con.sql("""
        SELECT reason, count(*) AS rows_removed,
               round(100.0 * count(*) / (SELECT count(*) FROM warehouse.fact_order_items), 2) AS pct_of_central
        FROM warehouse.clean_removal_log GROUP BY reason ORDER BY rows_removed DESC
    """).df()


def build(reingest: bool = False) -> dict[str, pd.DataFrame]:
    con = connect()
    if reingest:
        ingest(con)
    run_sql_file(con, "etl_fact_order_items.sql")
    run_sql_file(con, "clean_reference.sql")
    out = {"reconciliation": reconciliation(con), "clean_removals": removal_summary(con)}
    # Parquet snapshot of the frozen clean reference: the input of every experiment.
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY warehouse.fact_order_items_clean TO '{PROCESSED_DIR / 'fact_order_items_clean.parquet'}' (FORMAT parquet)")
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in out.items():
        df.to_markdown(TABLES_DIR / f"{name}.md", index=False)
    con.close()
    return out


def load_clean() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED_DIR / "fact_order_items_clean.parquet")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--reingest", action="store_true", help="reload the raw CSVs into the source schemas first")
    args = p.parse_args()
    for name, df in build(args.reingest).items():
        print(f"\n## {name}\n{df.to_string(index=False)}")
