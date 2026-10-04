"""Rule-based baseline (Phase 6): deterministic GX suite, optionally plus one statistical rule family.

Variants (the ablation from roadmap Phase 6):
    rules_det        completeness + validity + uniqueness + consistency
    rules_det+zscore / rules_det+modz / rules_det+iqr   deterministic plus one statistical family
"""
from __future__ import annotations

import pandas as pd

from dq.rules.gx_suite import GXValidator, build_rules, prepare_validation_frame
from dq.rules.profile import learn_rule_profile

STAT_METHODS = ["zscore", "modz", "iqr"]


def load_source_reference() -> dict:
    """Master data owned by the source services, used for inclusion-dependency checks."""
    from dq.ingest import connect
    con = connect(read_only=True)
    try:
        ref = {
            "customer_id": set(con.sql("SELECT customer_id FROM src_customers.customers").df()["customer_id"]),
            "product_id": set(con.sql("SELECT product_id FROM src_catalog.products").df()["product_id"]),
            "seller_id": set(con.sql("SELECT seller_id FROM src_catalog.sellers").df()["seller_id"]),
            "product_category": con.sql(
                "SELECT product_id, product_category FROM warehouse.fact_order_items "
                "WHERE product_category IS NOT NULL GROUP BY ALL").df().set_index("product_id")["product_category"],
        }
    finally:
        con.close()
    return ref


class RuleBaseline:
    def __init__(self):
        self.profile: dict | None = None
        self.validator = GXValidator()

    def fit(self, train_clean: pd.DataFrame, sources: dict | None = None) -> "RuleBaseline":
        self.profile = learn_rule_profile(train_clean, sources if sources is not None else load_source_reference())
        return self

    def predict(self, df: pd.DataFrame) -> tuple[dict[str, pd.Series], pd.DataFrame, dict]:
        """Returns ({variant: 0/1 Series indexed by _row_id}, rule hit matrix, timing info)."""
        v = prepare_validation_frame(df, self.profile)
        rules = build_rules(self.profile, stat_method=None)
        for m in STAT_METHODS:
            rules += [r for r in build_rules(self.profile, m) if r.dimension == "S"]
        hits, info = self.validator.validate(v, rules)
        det_cols = [c for c in hits.columns if not c.split(":")[0] in STAT_METHODS]
        det = hits[det_cols].any(axis=1)
        preds = {"rules_det": det.astype(int)}
        for m in STAT_METHODS:
            stat = hits[[c for c in hits.columns if c.startswith(f"{m}:")]].any(axis=1)
            preds[f"rules_det+{m}"] = (det | stat).astype(int)
        return preds, hits, info

    def summary_profile(self) -> dict:
        """The profile without the large reference sets, for saving next to results."""
        p = dict(self.profile)
        p["sources"] = {k: f"<{len(v)} values>" for k, v in p["sources"].items()}
        return p
