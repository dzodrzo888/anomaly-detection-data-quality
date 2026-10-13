"""Phase 11 evidence: does "rules OR ML" beat either part alone, and which ML model / threshold to package?

    python scripts/eval_hybrid.py

Selection (model, threshold quantile) uses the seed-0 injection only; the chosen setting and all
candidates are then reported on seeds 1-5 at every rate. Writes results/tables/a8_hybrid.md and
results/track_a/hybrid_metrics.csv.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from dq.config import RESULTS_DIR, TABLES_DIR, load_yaml
from dq.etl import load_clean
from dq.evaluate import record_metrics, recall_by_type
from dq.experiment import get_dataset, make_split
from dq.features import FeatureBuilder
from dq.models import make_model, training_scores
from dq.rules import RuleBaseline

CANDIDATES = ["lof", "autoencoder"]
QUANTILES = [0.95, 0.98, 0.99]


def evaluate(clean, rules, tuned, cfg, rate, seed):
    dirty, labels = get_dataset(clean, rate, seed, cfg["injection_config"])
    split = make_split(clean, dirty, labels)
    ids = split.test["_row_id"]
    rule_pred = rules.predict(split.test)[0]["rules_det"].loc[ids].to_numpy()
    rows, by_type = [], []
    fb = FeatureBuilder(structural=True).fit(split.train_clean)
    X_train, X_test = fb.transform(split.train_clean), fb.transform(split.test)
    for name in CANDIDATES:
        m = make_model(name, seed, **tuned[name]["clean"]).fit(X_train)
        # thresholds come from the scores on the clean training data, as in the main experiments
        train_scores, test_scores = training_scores(m, X_train), m.score(X_test)
        for q in QUANTILES:
            ml = (test_scores > np.quantile(train_scores, q)).astype(int)
            for combo, pred in [("ml_only", ml), ("hybrid", np.maximum(ml, rule_pred))]:
                k = {"rate": rate, "seed": seed, "model": name, "q": q, "combo": combo}
                rows.append({**k, **record_metrics(split.y_test, pred, test_scores if combo == "ml_only" else None)})
                if combo == "hybrid":
                    by_type.append(recall_by_type(ids, pred, labels).assign(**k))
    k = {"rate": rate, "seed": seed, "model": "-", "q": np.nan, "combo": "rules_only"}
    rows.append({**k, **record_metrics(split.y_test, rule_pred)})
    by_type.append(recall_by_type(ids, rule_pred, labels).assign(**k))
    return rows, by_type


def main():
    cfg = load_yaml("experiment_base.yaml")
    tuned = load_yaml("tuned_params.yaml")
    clean = load_clean()
    rules = RuleBaseline()
    rules.fit(make_split(clean, clean, clean.iloc[:0][["_row_id"]]).train_clean)

    # 1) selection on the tuning seed
    sel_rows, _ = evaluate(clean, rules, tuned, cfg, cfg["tuning_rate"], cfg["tuning_seed"])
    sel = pd.DataFrame(sel_rows)
    hyb = sel[sel["combo"] == "hybrid"].sort_values("f1", ascending=False)
    best = hyb.iloc[0]
    print("selection on seed 0:\n", hyb[["model", "q", "precision", "recall", "f1"]].round(3).to_string(index=False))
    print(f"chosen: {best['model']} q={best['q']}")

    # 2) report on the evaluation seeds
    rows, by_type = [], []
    for rate, seed in itertools.product(cfg["rates"], cfg["seeds"]):
        r, b = evaluate(clean, rules, tuned, cfg, rate, seed)
        rows += r
        by_type += b
        print(f"rate={rate} seed={seed} done", flush=True)
    m = pd.DataFrame(rows)
    m["chosen"] = (m["model"] == best["model"]) & (m["q"] == best["q"])
    out = RESULTS_DIR / "track_a"
    m.to_csv(out / "hybrid_metrics.csv", index=False)
    pd.concat(by_type, ignore_index=True).to_csv(out / "hybrid_recall_by_type.csv", index=False)

    g = m.groupby(["rate", "combo", "model", "q"], dropna=False)[["precision", "recall", "f1"]]
    t = g.mean().round(3).astype(str) + " ± " + g.std().round(3).astype(str)
    t = t.reset_index()
    t["q"] = t["q"].map(lambda v: "-" if pd.isna(v) else v)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    (TABLES_DIR / "a8_hybrid.md").write_text(
        f"### Hybrid detector: rules OR ML (selected on seed 0: {best['model']}, q = {best['q']}), mean ± sd over seeds 1-5\n\n"
        + t.to_markdown(index=False) + "\n")
    print(t[t["rate"] == 0.05].to_string(index=False))


if __name__ == "__main__":
    main()
