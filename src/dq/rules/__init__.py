"""Rule-based baseline (Phase 6): deterministic GX suite, optionally plus one statistical rule family.

Variants (the ablation from roadmap Phase 6):
    rules_det        completeness + validity + uniqueness + consistency
    rules_det+zscore / rules_det+modz / rules_det+iqr   deterministic plus one statistical family

Review extensions (fixed before the runs, no selection on results):
    rules_det+logz / +logmodz / +logiqr   the statistical families on log1p(x) (skewed amounts)
    rules_det+hist                        + key uniqueness against already-loaded batches
    rules_det+ctx                         + per-category price bound (contextual)
    rules_det+burst                       + windowed freight residual (collective)
    rules_det+fresh                       + purchase-to-load lag within the clean range (timeliness, D18)
    rules_ext                             det + hist + ctx + burst
    rules_ext+logmodz                     rules_ext + log-scale modified z-score
`rules_det` itself is unchanged, so the GX = DuckDB = BigQuery equivalence result still holds for it.
"""
from __future__ import annotations

import pandas as pd

from dq.rules.gx_suite import EXTRA_RULES, GXValidator, build_extra_rules, build_rules, prepare_validation_frame
from dq.rules.profile import learn_rule_profile

STAT_METHODS = ["zscore", "modz", "iqr", "logz", "logmodz", "logiqr"]
FAMILIES = set(STAT_METHODS) | set(EXTRA_RULES)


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

    def fit(self, train_clean: pd.DataFrame, sources: dict | None = None, extra: dict | None = None
            ) -> "RuleBaseline":
        """extra: parameters of the review-extension rules (default: configs/tuned_rules.yaml if present)."""
        if extra is None:
            from dq.config import CONFIG_DIR, load_yaml
            extra = load_yaml("tuned_rules.yaml") if (CONFIG_DIR / "tuned_rules.yaml").exists() else {}
        self.profile = learn_rule_profile(train_clean, sources if sources is not None else load_source_reference(),
                                          extra)
        return self

    def predict(self, df: pd.DataFrame, history: pd.DataFrame | None = None
                ) -> tuple[dict[str, pd.Series], pd.DataFrame, dict]:
        """Returns ({variant: 0/1 Series indexed by _row_id}, rule hit matrix, timing info).

        `history`: batches that were loaded before `df` (for the `hist` uniqueness rule); None = no history.
        """
        v = prepare_validation_frame(df, self.profile, history)
        rules = build_rules(self.profile, stat_method=None)
        for m in STAT_METHODS:
            rules += [r for r in build_rules(self.profile, m) if r.dimension == "S"]
        rules += build_extra_rules(self.profile)
        hits, info = self.validator.validate(v, rules)
        family = lambda f: hits[[c for c in hits.columns if c.split(":")[0] == f]].any(axis=1)  # noqa: E731
        det = hits[[c for c in hits.columns if c.split(":")[0] not in FAMILIES]].any(axis=1)
        preds = {"rules_det": det.astype(int)}
        for m in STAT_METHODS + list(EXTRA_RULES):
            preds[f"rules_det+{m}"] = (det | family(m)).astype(int)
        ext = det | family("hist") | family("ctx") | family("burst")
        preds["rules_ext"] = ext.astype(int)
        preds["rules_ext+logmodz"] = (ext | family("logmodz")).astype(int)
        return preds, hits, info

    def summary_profile(self) -> dict:
        """The profile without the large reference sets, for saving next to results."""
        p = dict(self.profile)
        p["sources"] = {k: f"<{len(v)} values>" for k, v in p["sources"].items()}
        p["burst"] = {k: v for k, v in p["burst"].items() if k != "expected_freight"}
        p["contextual"] = {"n_categories": len(p["contextual"]["price_by_category"]),
                           "price_global": p["contextual"]["price_global"]}
        return p
