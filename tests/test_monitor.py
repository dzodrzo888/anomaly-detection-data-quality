"""The packaged monitor (Phase 11): fit, save/load round trip, tiered scan output, CLI wiring."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dq.cli import main
from dq.config import TRAIN_END, load_yaml
from dq.inject import inject
from dq.monitor import Monitor


@pytest.fixture(scope="module")
def data():
    from dq.etl import load_clean
    clean = load_clean()
    ref = clean[clean["_batch_id"] < TRAIN_END].sample(4000, random_state=0)
    new = clean[clean["_batch_id"] >= TRAIN_END].sample(3000, random_state=0)
    cfg = load_yaml("injection_base.yaml")
    res = inject(new, cfg, seed=5, reference=ref)
    return ref, res.df, res.labels


@pytest.fixture(scope="module")
def monitor(data):
    ref, _, _ = data
    return Monitor(model="iforest", params={"n_estimators": 50, "max_samples": 512}).fit(ref, sources={})


def test_scan_output_is_tiered_and_explained(monitor, data):
    _, dirty, labels = data
    rep = monitor.scan(dirty)
    assert len(rep) == len(dirty) and rep["_row_id"].is_unique
    assert set(rep["severity"]) <= {"", "error", "warning"}
    errors, warnings = rep[rep["severity"] == "error"], rep[rep["severity"] == "warning"]
    assert (errors["violated_rules"] != "").all() and (errors["dimensions"] != "").all()
    assert (warnings["violated_rules"] == "").all() and (warnings["ml_top_features"] != "").all()
    assert ((rep["flag"] == 1) == (rep["severity"] != "")).all()
    # rule tier catches the deterministic schema violations it is built for
    neg = labels.loc[labels["subtype"] == "negative_price", "_row_id"]
    assert (rep.set_index("_row_id").loc[neg, "severity"] == "error").all()


def test_save_load_roundtrip(monitor, data, tmp_path):
    _, dirty, _ = data
    path = tmp_path / "m.pkl"
    monitor.save(path)
    again = Monitor.load(path)
    a, b = monitor.scan(dirty.head(500)), again.scan(dirty.head(500))
    pd.testing.assert_frame_equal(a, b)
    assert len(again.rule_table()) > 0


def test_cli_fit_scan_rules(data, tmp_path, capsys):
    ref, dirty, labels = data
    ref.to_parquet(tmp_path / "ref.parquet", index=False)
    dirty.to_parquet(tmp_path / "new.parquet", index=False)
    labels.to_parquet(tmp_path / "labels.parquet", index=False)
    main(["fit", "--reference", str(tmp_path / "ref.parquet"), "--out", str(tmp_path / "m.pkl"),
          "--model", "iforest", "--sources", "none"])
    main(["scan", str(tmp_path / "new.parquet"), "--monitor", str(tmp_path / "m.pkl"),
          "--out", str(tmp_path / "scan"), "--labels", str(tmp_path / "labels.parquet")])
    main(["rules", "--monitor", str(tmp_path / "m.pkl")])
    rows = pd.read_csv(tmp_path / "scan" / "rows.csv")
    assert len(rows) == len(dirty)
    summary = (tmp_path / "scan" / "summary.md").read_text()
    assert "errors (rule violations)" in summary and "Against labels" in summary
    assert "not_null:price" in capsys.readouterr().out
    assert np.isfinite(rows["ml_score"]).all()
