"""Every injector must change exactly the rows it labels, and only the labeled column(s)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dq.config import load_yaml
from dq.inject import REGISTRY, apply_drift, inject, plan_counts
from dq.inject.base import InjectionContext, split_counts

META = {"_row_id", "_batch_id", "_source_loaded_at"}


@pytest.fixture(scope="module")
def clean():
    from dq.etl import load_clean
    # a 2017 + 2018 sample keeps tests fast but still covers both periods
    df = load_clean()
    return df.sample(12_000, random_state=0).sort_values("_row_id").reset_index(drop=True)


def _same(a: pd.Series, b: pd.Series) -> np.ndarray:
    return ((a == b) | (a.isna() & b.isna())).to_numpy()


@pytest.mark.parametrize("atype,subtype", [(t, s) for t, subs in REGISTRY.items() for s in subs])
def test_injector_changes_only_labeled_cells(clean, atype, subtype):
    ctx = InjectionContext(df=clean.copy(), rng=np.random.default_rng(7), reference=clean)
    REGISTRY[atype][subtype](ctx, 50, {})
    res = ctx.result()
    labels = res.labels
    assert len(labels) > 0 and (labels["anomaly_type"] == atype).all() and (labels["subtype"] == subtype).all()
    assert labels["_row_id"].is_unique

    if atype == "duplicate":
        assert len(res.df) == len(clean) + len(labels)
        assert set(labels["_row_id"]).isdisjoint(set(clean["_row_id"]))
        # originals untouched
        orig = res.df[res.df["_row_id"].isin(clean["_row_id"])].sort_values("_row_id").reset_index(drop=True)
        pd.testing.assert_frame_equal(orig[clean.columns], clean, check_dtype=False)
        return

    assert len(res.df) == len(clean)
    after = res.df.set_index("_row_id").loc[clean["_row_id"]]
    before = clean.set_index("_row_id")
    labeled = set(labels["_row_id"])
    for col in before.columns:
        unchanged = _same(before[col], after[col])
        changed_ids = set(before.index[~unchanged])
        assert changed_ids <= labeled, f"{col}: unlabeled rows changed"
        if changed_ids:
            # only the labeled column may change for those rows
            cols_for_rows = {part for v in labels.loc[labels["_row_id"].isin(changed_ids), "column"]
                             for part in str(v).split(",")}
            assert col in cols_for_rows, f"{col} changed but labels say {cols_for_rows}"
    # every labeled row really changed (no silent no-ops)
    diff = ~np.column_stack([_same(before[c], after[c]) for c in before.columns]).all(axis=1)
    assert set(before.index[diff]) == labeled


def test_inject_is_deterministic_and_non_overlapping(clean):
    cfg = load_yaml("injection_base.yaml")
    a = inject(clean, cfg, seed=3)
    b = inject(clean, cfg, seed=3)
    pd.testing.assert_frame_equal(a.df, b.df)
    pd.testing.assert_frame_equal(a.labels, b.labels)
    assert a.labels["_row_id"].is_unique                      # at most one anomaly per row
    c = inject(clean, cfg, seed=4)
    assert not a.labels["_row_id"].equals(c.labels["_row_id"])


def test_inject_respects_rate_and_mix(clean):
    cfg = load_yaml("injection_base.yaml")
    cfg["total_rate"] = 0.10
    res = inject(clean, cfg, seed=1)
    plan = plan_counts(len(clean), cfg)
    expected = sum(plan.values())
    # collective bursts are rounded to whole bursts
    assert abs(len(res.labels) - expected) <= cfg["params"]["collective"]["burst_size"]
    shares = res.labels["anomaly_type"].value_counts(normalize=True)
    for t, w in cfg["mix"].items():
        assert abs(shares[t] - w) < 0.05


def test_split_counts_sums_exactly():
    assert sum(split_counts(101, {"a": 1, "b": 1, "c": 1}).values()) == 101


def test_contextual_outliers_stay_below_global_cap(clean):
    ctx = InjectionContext(df=clean.copy(), rng=np.random.default_rng(1), reference=clean)
    REGISTRY["outlier"]["contextual"](ctx, 40, {"global_cap": 260.0})
    ids = ctx.result().labels["_row_id"]
    prices = ctx.df.set_index("_row_id").loc[ids, "price"]
    assert (prices <= 260.0).all()


@pytest.mark.parametrize("scenario", load_yaml("drift_scenarios.yaml")["scenarios"])
def test_drift_only_touches_drifted_batches(clean, scenario):
    start = load_yaml("drift_scenarios.yaml")["start_batch"]
    sc = {**scenario, "start_batch": start}
    res = apply_drift(clean, sc, np.random.default_rng(0))
    pre_before = clean[clean["_batch_id"] < start].reset_index(drop=True)
    pre_after = res.df[res.df["_batch_id"] < start].reset_index(drop=True)
    pd.testing.assert_frame_equal(pre_before, pre_after)
    lab = res.batch_labels.set_index("_batch_id")["drifted"]
    assert (lab[lab.index >= start] == 1).all() and (lab[lab.index < start] == 0).all()
