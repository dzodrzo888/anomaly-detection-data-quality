"""Where a check can run (Section 4.4, Decision D18): on load in a source service, or only centrally.

Every column of the central table is produced by exactly one of the four source services (dq.ingest).
A rule can run on load in a service when every column it reads belongs to that service and it needs no
other service's master data. Everything else (foreign keys, the product -> category dependency, payment
vs items, rules that mix catalog and order attributes) can only run after integration.

The service view used here is the projection of the central row onto the columns that service owns,
i.e. the service's own record that contributed to the row.
"""
from __future__ import annotations

from dq.config import TS_COLS

SERVICES = ["src_orders", "src_payments", "src_catalog", "src_customers"]
CENTRAL = "central"

OWNER = {
    **{c: "src_orders" for c in ["order_id", "order_item_id", "customer_id", "product_id", "seller_id",
                                 "order_status", "price", "freight_value", "order_items_value",
                                 "order_item_count", "_batch_id", "_source_loaded_at", *TS_COLS]},
    **{c: "src_payments" for c in ["order_payment_value", "payment_type", "payment_installments"]},
    **{c: "src_catalog" for c in ["product_category", "product_weight_g", "product_length_cm",
                                  "product_height_cm", "product_width_cm", "product_photos_qty", "seller_state"]},
    "customer_state": "src_customers",
}

# Columns read by the rules whose name does not end in a single column.
RULE_COLUMNS = {
    "not_null_if_delivered:delivered_customer_ts": ["delivered_customer_ts", "order_status"],
    "unique:order_id+order_item_id": ["order_id", "order_item_id"],
    "hist:order_id+order_item_id": ["order_id", "order_item_id"],
    "payment_equals_items": ["order_payment_value", "order_items_value"],
    "fd:product_id->product_category": ["product_id", "product_category"],
    "ctx:price_by_category": ["price", "product_category"],
    "burst:freight_by_seller_state": ["freight_value", "seller_state", "customer_state"],
    "fresh:load_lag": ["purchase_ts", "_source_loaded_at"],
}
NEEDS_OTHER_SERVICE = {"fk"}      # inclusion dependencies look up another service's master data


def rule_columns(rule: str) -> list[str]:
    if rule in RULE_COLUMNS:
        return RULE_COLUMNS[rule]
    family, _, rest = rule.partition(":")
    if family == "order":                                   # order:a>=b
        return rest.split(">=")
    return [rest]


def rule_placement(rule: str) -> str:
    """The source service that can run `rule` on load, or CENTRAL."""
    if rule.split(":")[0] in NEEDS_OTHER_SERVICE:
        return CENTRAL
    owners = {OWNER[c] for c in rule_columns(rule)}
    return owners.pop() if len(owners) == 1 else CENTRAL
