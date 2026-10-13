"""Rule placement (D18) and the freshness rule."""
from __future__ import annotations

import pandas as pd
import pytest

from dq.config import TRAIN_END, TS_FORMAT
from dq.placement import CENTRAL, OWNER, rule_placement
from dq.rules import RuleBaseline


def test_every_central_column_has_one_owner():
    from dq.etl import load_clean
    cols = [c for c in load_clean().columns if c != "_row_id"]
    assert set(cols) <= set(OWNER)


@pytest.mark.parametrize("rule, where", [
    ("not_null:price", "src_orders"),
    ("range:order_payment_value", "src_payments"),
    ("in_set:seller_state", "src_catalog"),
    ("in_set:customer_state", "src_customers"),
    ("order:delivered_customer_ts>=purchase_ts", "src_orders"),
    ("unique:order_id+order_item_id", "src_orders"),
    ("fresh:load_lag", "src_orders"),
    ("fk:product_id", CENTRAL),
    ("fd:product_id->product_category", CENTRAL),
    ("payment_equals_items", CENTRAL),
    ("burst:freight_by_seller_state", CENTRAL),
])
def test_rule_placement(rule, where):
    assert rule_placement(rule) == where


def test_freshness_rule_flags_late_loads_only():
    from dq.etl import load_clean
    df = load_clean()
    train = df[df["_batch_id"] < TRAIN_END]
    test = df[df["_batch_id"] >= TRAIN_END].sample(2000, random_state=1).sort_values("_row_id").reset_index(drop=True)
    sources = {c: set(df[c]) for c in ["customer_id", "product_id", "seller_id"]}
    sources["product_category"] = df.groupby("product_id")["product_category"].first()
    rb = RuleBaseline().fit(train, sources)
    late = test.iloc[:20].copy()
    late["_source_loaded_at"] = (pd.to_datetime(late["_source_loaded_at"]) + pd.Timedelta(days=7)).dt.strftime(TS_FORMAT)
    v = pd.concat([test.iloc[20:], late], ignore_index=True)
    preds, hits, _ = rb.predict(v)
    flagged = set(v.loc[hits["fresh:load_lag"].to_numpy(), "_row_id"])
    assert flagged == set(late["_row_id"])
    late_ids = late["_row_id"].to_numpy()
    assert preds["rules_det+fresh"].loc[late_ids].all()   # rules_det itself has no timeliness rule
