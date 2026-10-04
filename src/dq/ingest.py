"""Phase 2/3: load raw Olist CSVs into DuckDB as four independent "source services".

Each service owns its own schema, mirroring Section 4.1 of the thesis: independent
services that produce their own data, which must be centralised before analysis.

    src_orders     order lifecycle and line items      (orders, order_items)
    src_customers  customer master data                (customers)
    src_catalog    products, sellers, category names   (products, sellers, category_translation)
    src_payments   payment transactions                (order_payments)

Every source table carries an `_extract_week` column emulating periodic batch extracts.
"""
from __future__ import annotations

import duckdb

from dq.config import DB_PATH, RAW_DIR, RAW_FILES

SERVICES = {
    "src_orders": ["orders", "order_items"],
    "src_customers": ["customers"],
    "src_catalog": ["products", "sellers", "category_translation"],
    "src_payments": ["order_payments"],
}

# Explicit types so that IDs and zip prefixes are never parsed as numbers.
COLUMN_TYPES = {
    "orders": {"order_id": "VARCHAR", "customer_id": "VARCHAR", "order_status": "VARCHAR",
               "order_purchase_timestamp": "TIMESTAMP", "order_approved_at": "TIMESTAMP",
               "order_delivered_carrier_date": "TIMESTAMP", "order_delivered_customer_date": "TIMESTAMP",
               "order_estimated_delivery_date": "TIMESTAMP"},
    "order_items": {"order_id": "VARCHAR", "order_item_id": "INTEGER", "product_id": "VARCHAR",
                    "seller_id": "VARCHAR", "shipping_limit_date": "TIMESTAMP", "price": "DOUBLE",
                    "freight_value": "DOUBLE"},
    "customers": {"customer_id": "VARCHAR", "customer_unique_id": "VARCHAR",
                  "customer_zip_code_prefix": "VARCHAR", "customer_city": "VARCHAR", "customer_state": "VARCHAR"},
    "order_payments": {"order_id": "VARCHAR", "payment_sequential": "INTEGER", "payment_type": "VARCHAR",
                       "payment_installments": "INTEGER", "payment_value": "DOUBLE"},
    "products": {"product_id": "VARCHAR", "product_category_name": "VARCHAR",
                 "product_name_lenght": "INTEGER", "product_description_lenght": "INTEGER",
                 "product_photos_qty": "INTEGER", "product_weight_g": "DOUBLE", "product_length_cm": "DOUBLE",
                 "product_height_cm": "DOUBLE", "product_width_cm": "DOUBLE"},
    "sellers": {"seller_id": "VARCHAR", "seller_zip_code_prefix": "VARCHAR", "seller_city": "VARCHAR",
                "seller_state": "VARCHAR"},
    "category_translation": {"product_category_name": "VARCHAR", "product_category_name_english": "VARCHAR"},
}

# How each service stamps its extract week (emulated batch load).
EXTRACT_WEEK_SQL = {
    "orders": "date_trunc('week', order_purchase_timestamp)",
    "order_items": "(SELECT date_trunc('week', o.order_purchase_timestamp) FROM src_orders.orders o "
                   "WHERE o.order_id = t.order_id)",
    "order_payments": "(SELECT date_trunc('week', o.order_purchase_timestamp) FROM src_orders.orders o "
                      "WHERE o.order_id = t.order_id)",
    "customers": "(SELECT min(date_trunc('week', o.order_purchase_timestamp)) FROM src_orders.orders o "
                 "WHERE o.customer_id = t.customer_id)",
}


def connect(path=DB_PATH, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)


def _read_csv_sql(table: str) -> str:
    path = RAW_DIR / RAW_FILES[table]
    cols = ", ".join(f"'{c}': '{t}'" for c, t in COLUMN_TYPES[table].items())
    return f"read_csv('{path}', header=true, columns={{{cols}}})"


def ingest(con: duckdb.DuckDBPyConnection | None = None) -> dict[str, int]:
    """(Re)create all source schemas from the raw CSVs. Returns row counts per table."""
    con = con or connect()
    counts = {}
    # orders first, the other extracts derive their week from it
    order = ["orders", "order_items", "order_payments", "customers", "products", "sellers", "category_translation"]
    owner = {t: s for s, ts in SERVICES.items() for t in ts}
    for schema in SERVICES:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for table in order:
        schema = owner[table]
        week = EXTRACT_WEEK_SQL.get(table, "NULL::TIMESTAMP")
        con.execute(
            f"CREATE OR REPLACE TABLE {schema}.{table} AS "
            f"SELECT t.*, {week} AS _extract_week FROM {_read_csv_sql(table)} t"
        )
        counts[f"{schema}.{table}"] = con.execute(f"SELECT count(*) FROM {schema}.{table}").fetchone()[0]
    return counts


if __name__ == "__main__":
    for name, n in ingest().items():
        print(f"{name:40s} {n:>8,d}")
