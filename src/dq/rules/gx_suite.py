"""Phase 6: the rule-based baseline in Great Expectations 1.x (Section 3.1).

GX is wrapped in this one module so the rest of the code does not depend on its API.
Each expectation is tagged with the data-quality dimension it checks (Section 3.1.1):
completeness (C), validity (V), uniqueness (U), consistency (K), accuracy via statistical bounds (S)
and timeliness (T).

Validation uses result_format COMPLETE with `_row_id` as the index column, which turns the
validation result into a record-level 0/1 prediction per expectation.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass

os.environ.setdefault("GX_ANALYTICS_ENABLED", "False")

import great_expectations as gx  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from dq.config import ID_COLS, TS_COLS, TS_FORMAT  # noqa: E402
from dq.rules.profile import freight_residual, load_lag_hours, statistical_bounds, windowed_residual  # noqa: E402

logging.getLogger("great_expectations").setLevel(logging.ERROR)

E = gx.expectations
ID_REGEX = r"^[0-9a-f]{32}$"
TS_REGEX = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"


@dataclass
class Rule:
    name: str
    dimension: str          # C, V, U, K, S (accuracy), T
    expectation: object
    keep_first_duplicate: bool = False


def prepare_validation_frame(df: pd.DataFrame, profile: dict, history: pd.DataFrame | None = None) -> pd.DataFrame:
    """Add the derived columns some rules need (parsed timestamps, payment difference, catalog lookup).

    This mirrors how a warehouse check would be written as a view over the landing table.
    Review extensions: `_price_ctx_excess` (contextual rule), `_freight_burst` (collective rule) and
    `_key_in_history` (uniqueness against batches that were already loaded, `history`), `_load_lag_hours`
    (freshness rule).
    """
    v = df.copy()
    for c in TS_COLS:
        v[f"_{c}_dt"] = pd.to_datetime(v[c], format=TS_FORMAT, errors="coerce")
    v["_payment_diff"] = v["order_payment_value"] - v["order_items_value"]
    catalog = profile["sources"].get("product_category")
    v["_catalog_category"] = v["product_id"].map(catalog) if catalog is not None else np.nan
    if "contextual" in profile:
        ctx = profile["contextual"]
        lp = np.log1p(pd.to_numeric(v["price"], errors="coerce").clip(lower=0))
        glo, ghi = ctx["price_global"]
        lo = v["product_category"].map({c: b[0] for c, b in ctx["price_by_category"].items()}).fillna(glo)
        hi = v["product_category"].map({c: b[1] for c, b in ctx["price_by_category"].items()}).fillna(ghi)
        # distance outside the category's band in log space (0 inside); NaN price stays NaN (ignored)
        v["_price_ctx_excess"] = (lp - hi).clip(lower=0) - (lo - lp).clip(lower=0)
    if "burst" in profile:
        b = profile["burst"]
        v["_freight_burst"] = windowed_residual(v, freight_residual(v, b["expected_freight"]), b["window"])
    v["_load_lag_hours"] = load_lag_hours(v)
    keys = v["order_id"].astype(str) + "|" + v["order_item_id"].astype(str)
    if history is not None and len(history):
        hist = set(history["order_id"].astype(str) + "|" + history["order_item_id"].astype(str))
        v["_key_in_history"] = keys.isin(hist)
    else:
        v["_key_in_history"] = False
    return v


EXTRA_RULES = ("hist", "ctx", "burst", "fresh")


def build_extra_rules(profile: dict) -> list[Rule]:
    """Review extensions: rules a practitioner would add once the deterministic suite is in place.

    hist:  a key may not repeat a key that was already loaded in an earlier batch (Uniqueness);
    ctx:   price inside its category's log-price band, learned on clean training data (contextual outliers);
    burst: rolling median of the freight residual over consecutive orders (collective outliers);
    fresh: hours from purchase to load inside the range seen in clean training (Timeliness, Section 3.1.1).
    """
    return [
        Rule("hist:order_id+order_item_id", "U",
             E.ExpectColumnValuesToBeInSet(column="_key_in_history", value_set=[False])),
        Rule("ctx:price_by_category", "S",
             E.ExpectColumnValuesToBeBetween(column="_price_ctx_excess", min_value=0, max_value=0)),
        Rule("burst:freight_by_seller_state", "S",
             E.ExpectColumnValuesToBeBetween(column="_freight_burst", max_value=profile["burst"]["threshold"])),
        Rule("fresh:load_lag", "T",
             E.ExpectColumnValuesToBeBetween(column="_load_lag_hours", min_value=profile["freshness"]["min_lag_hours"],
                                             max_value=profile["freshness"]["max_lag_hours"])),
    ]


def build_rules(profile: dict, stat_method: str | None = None) -> list[Rule]:
    rules: list[Rule] = []
    add = lambda name, dim, exp, **kw: rules.append(Rule(name, dim, exp, **kw))  # noqa: E731

    # --- Completeness: required columns never null in the clean profile ------------------------
    for c in profile["required_columns"]:
        add(f"not_null:{c}", "C", E.ExpectColumnValuesToNotBeNull(column=c))
    add("not_null_if_delivered:delivered_customer_ts", "C",
        E.ExpectColumnValuesToNotBeNull(column="delivered_customer_ts",
                                        row_condition='order_status=="delivered"', condition_parser="pandas"))

    # --- Validity: format, allowed values, domain ranges ---------------------------------------
    for c in ID_COLS:
        add(f"regex_id:{c}", "V", E.ExpectColumnValuesToMatchRegex(column=c, regex=ID_REGEX))
    for c in TS_COLS:
        add(f"regex_ts:{c}", "V", E.ExpectColumnValuesToMatchRegex(column=c, regex=TS_REGEX))
    for c, values in profile["allowed_values"].items():
        add(f"in_set:{c}", "V", E.ExpectColumnValuesToBeInSet(column=c, value_set=values))
    domain = {"price": (0, True), "order_payment_value": (0, True), "product_weight_g": (0, True),
              "product_length_cm": (0, True), "product_height_cm": (0, True), "product_width_cm": (0, True),
              "freight_value": (0, False), "product_photos_qty": (1, False)}
    for c, (lo, strict) in domain.items():
        add(f"range:{c}", "V", E.ExpectColumnValuesToBeBetween(column=c, min_value=lo, strict_min=strict))
    lo, hi = profile["installments_range"]
    add("range:payment_installments", "V",
        E.ExpectColumnValuesToBeBetween(column="payment_installments", min_value=lo, max_value=hi))

    # --- Uniqueness: key dependency (order_id, order_item_id) ----------------------------------
    add("unique:order_id+order_item_id", "U",
        E.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "order_item_id"]), keep_first_duplicate=True)

    # --- Consistency: inclusion dependencies, functional dependency, cross-attribute -----------
    for c in ["customer_id", "product_id", "seller_id"]:
        ids = profile["sources"].get(c)
        if ids:
            add(f"fk:{c}", "K", E.ExpectColumnValuesToBeInSet(column=c, value_set=sorted(ids)))
    add("fd:product_id->product_category", "K",
        E.ExpectColumnPairValuesToBeEqual(column_A="product_category", column_B="_catalog_category",
                                          ignore_row_if="either_value_is_missing"))
    for a, b in [("approved_ts", "purchase_ts"), ("delivered_carrier_ts", "purchase_ts"),
                 ("delivered_customer_ts", "purchase_ts"), ("delivered_customer_ts", "delivered_carrier_ts")]:
        add(f"order:{a}>={b}", "K",
            E.ExpectColumnPairValuesAToBeGreaterThanB(column_A=f"_{a}_dt", column_B=f"_{b}_dt", or_equal=True,
                                                      ignore_row_if="either_value_is_missing"))
    tol = profile["payment_tolerance"]
    add("payment_equals_items", "K",
        E.ExpectColumnValuesToBeBetween(column="_payment_diff", min_value=-tol, max_value=tol))

    # --- Statistical rules (Section 3.1.2), thresholds learned from clean training data -------
    if stat_method:
        for c, (lo, hi) in statistical_bounds(profile, stat_method).items():
            add(f"{stat_method}:{c}", "S", E.ExpectColumnValuesToBeBetween(column=c, min_value=lo, max_value=hi))
    return rules


class GXValidator:
    """Runs a list of rules on a DataFrame and returns a row x rule boolean hit matrix."""

    def __init__(self):
        self.context = gx.get_context(mode="ephemeral")
        try:
            from great_expectations.data_context.types.base import ProgressBarsConfig
            self.context.variables.progress_bars = ProgressBarsConfig(globally=False)
        except Exception:  # progress bar config moved between GX versions
            pass
        source = self.context.data_sources.add_pandas("landing")
        self.batch_def = source.add_dataframe_asset("fact_order_items").add_batch_definition_whole_dataframe("all")
        self._n = 0

    def validate(self, df: pd.DataFrame, rules: list[Rule]) -> tuple[pd.DataFrame, dict]:
        self._n += 1
        suite = gx.ExpectationSuite(name=f"dq_baseline_{self._n}")
        for r in rules:
            suite.add_expectation(r.expectation)
        suite = self.context.suites.add(suite)
        batch = self.batch_def.get_batch(batch_parameters={"dataframe": df})
        t0 = time.perf_counter()
        result = batch.validate(suite, result_format={"result_format": "COMPLETE",
                                                      "unexpected_index_column_names": ["_row_id"]})
        elapsed = time.perf_counter() - t0

        by_id = {r.expectation.id: r for r in rules}
        hits = pd.DataFrame(False, index=pd.Index(df["_row_id"].to_numpy(), name="_row_id"),
                            columns=[r.name for r in rules])
        for res in result.results:
            rule = by_id[res.expectation_config.id]
            ids = [u["_row_id"] for u in (res.result.get("unexpected_index_list") or [])]
            if rule.keep_first_duplicate and ids:
                ids = _later_occurrences(df, ids)
            hits.loc[ids, rule.name] = True
        self.context.suites.delete(suite.name)
        return hits, {"validation_seconds": elapsed, "n_rules": len(rules), "success": result.success}


def _later_occurrences(df: pd.DataFrame, flagged_ids: list) -> list:
    """Decision D9: of each duplicated key, the first-loaded row is kept, the rest are flagged."""
    sub = df[df["_row_id"].isin(flagged_ids)].sort_values(["_source_loaded_at", "_row_id"])
    return sub.loc[sub.duplicated(["order_id", "order_item_id"], keep="first"), "_row_id"].tolist()
