"""Review extensions of the rule baseline (D12-D14): each new rule flags what it is meant to, and
leaves rules_det untouched."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dq.config import TRAIN_END
from dq.features import FeatureBuilder
from dq.rules import RuleBaseline
from dq.rules.profile import statistical_bounds


@pytest.fixture(scope="module")
def data():
    from dq.etl import load_clean
    df = load_clean()
    train = df[df["_batch_id"] < TRAIN_END]
    test = df[df["_batch_id"] >= TRAIN_END].sample(4000, random_state=0).sort_values("_row_id").reset_index(drop=True)
    sources = {c: set(df[c]) for c in ["customer_id", "product_id", "seller_id"]}
    sources["product_category"] = df.groupby("product_id")["product_category"].first()
    rb = RuleBaseline().fit(train, sources, {"ctx_method": "quantile", "ctx_param": 0.999,
                                             "burst_window": 15, "burst_quantile": 0.999})
    return rb, train, test


def test_log_bounds_are_monotone_maps(data):
    rb, train, _ = data
    b = statistical_bounds(rb.profile, "logmodz")["price"]
    lp = np.log1p(train["price"])
    med = lp.median()
    half = 3.5 * np.median(np.abs(lp - med)) / 0.6745
    assert b[1] == pytest.approx(np.expm1(med + half))


def test_history_rule_flags_keys_already_loaded(data):
    rb, train, test = data
    hist = pd.concat([train, test.iloc[:10].assign(_batch_id="2017-12-25")])
    preds, hits, _ = rb.predict(test, history=hist)
    flagged = set(hits.index[hits["hist:order_id+order_item_id"]])
    assert flagged == set(test["_row_id"].iloc[:10])
    assert (preds["rules_det"] == rb.predict(test)[0]["rules_det"]).all()   # rules_det unaffected


def test_contextual_rule_flags_price_far_above_category(data):
    rb, _, test = data
    t = test.copy()
    t.loc[:19, "price"] = t.loc[:19, "price"] * 50
    hits = rb.predict(t)[1]
    # a few categories (e.g. health_beauty) legitimately contain items 50x their median
    assert hits.loc[t["_row_id"].iloc[:20], "ctx:price_by_category"].mean() >= 0.85
    assert hits.loc[t["_row_id"].iloc[20:], "ctx:price_by_category"].mean() < 0.02


def test_burst_rule_flags_inflated_run_not_single_row(data):
    rb, _, test = data
    t = test.copy()
    g = t.groupby(["_batch_id", "seller_state"]).size()
    batch, state = g.idxmax()
    rows = t[(t["_batch_id"] == batch) & (t["seller_state"] == state)].sort_values("purchase_ts").index
    burst = rows[5:35]
    single = rows[-1]
    t.loc[burst, "freight_value"] *= 2.5
    t.loc[single, "freight_value"] *= 2.5
    hits = rb.predict(t)[1].loc[t["_row_id"]]
    hits.index = t.index
    # interior rows of the run have a full window inside it; low-residual stretches may stay below threshold
    assert hits.loc[burst[7:-7], "burst:freight_by_seller_state"].mean() > 0.7
    assert not hits.loc[single, "burst:freight_by_seller_state"]


def test_raw_feature_set_has_no_domain_features(data):
    _, train, test = data
    fb = FeatureBuilder.from_set("raw").fit(train)
    X = fb.transform(test)
    assert X.shape[1] == len(fb.columns_)
    assert not [c for c in fb.columns_ if c.startswith(("drv_", "dur_", "str_", "badparse_"))]
