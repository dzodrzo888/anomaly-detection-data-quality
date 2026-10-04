"""Phase 9: the deterministic rule baseline as warehouse SQL, for DuckDB and BigQuery.

The SQL is generated from the same rule profile as the GX suite, so the three engines check exactly
the same rules (an equivalence test reported in the thesis). Output: one row per `_row_id` with a
boolean column per rule and `any_violation`. NULLs never violate format/range/set rules, as in GX.
"""
from __future__ import annotations

from dq.config import ID_COLS, TS_COLS
from dq.rules.gx_suite import ID_REGEX, TS_REGEX

DIALECTS = {
    "duckdb": {
        "regex": lambda col, rx: f"regexp_full_match({col}, '{rx}')",
        "parse_ts": lambda col: f"try_strptime({col}, '%Y-%m-%d %H:%M:%S')",
    },
    "bigquery": {
        "regex": lambda col, rx: f"REGEXP_CONTAINS({col}, r'{rx}')",
        "parse_ts": lambda col: f"SAFE.PARSE_DATETIME('%Y-%m-%d %H:%M:%S', {col})",
    },
}


def _lit(v) -> str:
    return "'" + str(v).replace("'", "\\'") + "'"


def build_rule_sql(profile: dict, dialect: str, tables: dict[str, str]) -> str:
    """tables: logical name -> physical table for 'fact', 'customers', 'products', 'sellers'."""
    d = DIALECTS[dialect]
    checks: dict[str, str] = {}
    for c in profile["required_columns"]:
        checks[f"not_null__{c}"] = f"f.{c} IS NULL"
    checks["not_null_if_delivered__delivered_customer_ts"] = \
        "f.order_status = 'delivered' AND f.delivered_customer_ts IS NULL"
    for c in ID_COLS:
        checks[f"regex_id__{c}"] = f"NOT {d['regex'](f'f.{c}', ID_REGEX)}"
    for c in TS_COLS:
        checks[f"regex_ts__{c}"] = f"NOT {d['regex'](f'f.{c}', TS_REGEX)}"
    for c, values in profile["allowed_values"].items():
        checks[f"in_set__{c}"] = f"f.{c} NOT IN ({', '.join(_lit(v) for v in values)})"
    for c, op in {"price": "<= 0", "order_payment_value": "<= 0", "product_weight_g": "<= 0",
                  "product_length_cm": "<= 0", "product_height_cm": "<= 0", "product_width_cm": "<= 0",
                  "freight_value": "< 0", "product_photos_qty": "< 1"}.items():
        checks[f"range__{c}"] = f"f.{c} {op}"
    lo, hi = profile["installments_range"]
    checks["range__payment_installments"] = f"(f.payment_installments < {lo} OR f.payment_installments > {hi})"
    checks["unique__order_id_order_item_id"] = "dup.rn > 1"
    checks["fk__customer_id"] = "f.customer_id IS NOT NULL AND cu.customer_id IS NULL"
    checks["fk__product_id"] = "f.product_id IS NOT NULL AND pr.product_id IS NULL"
    checks["fk__seller_id"] = "f.seller_id IS NOT NULL AND se.seller_id IS NULL"
    checks["fd__product_category"] = "f.product_category <> cat.product_category"
    pt = {c: d["parse_ts"](f"f.{c}") for c in TS_COLS}
    for a, b in [("approved_ts", "purchase_ts"), ("delivered_carrier_ts", "purchase_ts"),
                 ("delivered_customer_ts", "purchase_ts"), ("delivered_customer_ts", "delivered_carrier_ts")]:
        checks[f"order__{a}_ge_{b}"] = f"{pt[a]} < {pt[b]}"
    tol = profile["payment_tolerance"]
    checks["payment_equals_items"] = f"ABS(f.order_payment_value - f.order_items_value) > {tol}"

    cols = ",\n    ".join(f"COALESCE({expr}, FALSE) AS {name}" for name, expr in checks.items())
    any_v = " OR ".join(f"COALESCE({expr}, FALSE)" for expr in checks.values())
    t = tables
    return f"""
WITH dup AS (
  SELECT _row_id, ROW_NUMBER() OVER (PARTITION BY order_id, order_item_id
                                     ORDER BY _source_loaded_at, _row_id) AS rn
  FROM {t['fact']}
),
cat AS (SELECT product_id, ANY_VALUE(product_category) AS product_category FROM {t['catalog_categories']} GROUP BY product_id)
SELECT
    f._row_id,
    f._batch_id,
    {cols},
    ({any_v}) AS any_violation
FROM {t['fact']} f
JOIN dup USING (_row_id)
LEFT JOIN {t['customers']} cu ON cu.customer_id = f.customer_id
LEFT JOIN {t['products']}  pr ON pr.product_id  = f.product_id
LEFT JOIN {t['sellers']}   se ON se.seller_id   = f.seller_id
LEFT JOIN cat ON cat.product_id = f.product_id
"""


def build_batch_metrics_sql(dialect: str, fact: str) -> str:
    """Weekly metrics table for drift monitoring at rest (Track B), same SQL for both engines."""
    d = DIALECTS[dialect]
    deliv = f"{d['parse_ts']('delivered_customer_ts')}"
    purch = f"{d['parse_ts']('purchase_ts')}"
    # DATETIME_DIFF in BigQuery and date_diff in DuckDB both count calendar-day boundaries
    diff = (f"DATETIME_DIFF({deliv}, {purch}, DAY)" if dialect == "bigquery"
            else f"date_diff('day', {purch}, {deliv})")
    # CASE instead of GREATEST: DuckDB's GREATEST skips NULLs, BigQuery's returns NULL
    pos = lambda c: f"CASE WHEN {c} < 0 THEN 0 ELSE {c} END"  # noqa: E731
    return f"""
SELECT
  _batch_id,
  COUNT(*)                                             AS n_rows,
  AVG(LN(1 + {pos('price')}))                          AS mean_log_price,
  AVG(LN(1 + {pos('freight_value')}))                  AS mean_log_freight_value,
  AVG(CASE WHEN delivered_customer_ts IS NULL THEN 1.0 ELSE 0.0 END) AS null_frac_delivered_customer_ts,
  AVG(CASE WHEN payment_type = 'credit_card' THEN 1.0 ELSE 0.0 END)  AS share_payment_credit_card,
  AVG({diff})                                          AS mean_delivery_days
FROM {fact}
GROUP BY _batch_id
ORDER BY _batch_id
"""


def build_bundle_queries(profile: dict, dialect: str, tables: dict[str, str]) -> dict[str, str]:
    """Compact queries for a manual console run: results small enough to download as CSV."""
    rules = build_rule_sql(profile, dialect, tables)
    names = [line.split(" AS ")[-1].strip().rstrip(",") for line in rules.splitlines()
             if line.strip().startswith("COALESCE(") and " AS " in line]
    counts = ",\n  ".join(f"COUNTIF({n}) AS {n}" if dialect == "bigquery"
                          else f"count(*) FILTER (WHERE {n}) AS {n}" for n in names)
    return {
        "01_flagged_rows": f"SELECT _row_id FROM ({rules}) AS r\nWHERE any_violation\nORDER BY _row_id\n",
        "02_rule_counts": f"SELECT\n  COUNT(*) AS n_rows,\n  {counts}\nFROM ({rules}) AS r\n",
        "03_batch_metrics": build_batch_metrics_sql(dialect, tables["fact"]),
    }
