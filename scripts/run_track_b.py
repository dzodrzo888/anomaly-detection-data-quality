"""Track B: batch-level drift detection on the clean test period with injected drift scenarios.

    python scripts/run_track_b.py [--seeds 1 2 3 4 5]

Reference = clean 2017 weeks with at least `min_rows` rows. Monitored = 35 weekly batches of 2018,
drift from configs/drift_scenarios.yaml:start_batch. A "no_drift" control scenario measures the false
alarm rate caused by natural year-over-year change alone.

Writes results/track_b/metrics.csv and alarms.csv.
"""
from __future__ import annotations

import argparse

import pandas as pd

from dq.config import RESULTS_DIR, TRAIN_END, environment_info, load_yaml, rng, write_json
from dq.drift_detect import BatchMLDetector, BatchProfiler, BatchRuleDetector, StatTestDetector, rolling_deltas
from dq.etl import load_clean
from dq.evaluate import batch_metrics
from dq.inject import apply_drift
from dq.models import make_model

OUT = RESULTS_DIR / "track_b"
MIN_ROWS = 500
WINDOW = 8
MODES = ["fixed", "rolling"]
ML_PARAMS = {
    "iforest": {"n_estimators": 200, "max_samples": "auto"},
    "lof": {"n_neighbors": 5},
    "autoencoder": {"bottleneck": 4, "hidden": 16, "epochs": 300, "batch_size": 8, "patience": 20, "val_share": 0.2},
}


def main(args):
    cfg = load_yaml("drift_scenarios.yaml")
    clean = load_clean()
    train = clean[clean["_batch_id"] < TRAIN_END]
    counts = train.groupby("_batch_id").size()
    ref = train[train["_batch_id"].isin(counts[counts >= MIN_ROWS].index)]
    test = clean[clean["_batch_id"] >= TRAIN_END]
    tcounts = test.groupby("_batch_id").size()
    test = test[test["_batch_id"].isin(tcounts[tcounts >= MIN_ROWS].index)].reset_index(drop=True)  # drops truncated last week

    profiler = BatchProfiler().fit(ref)
    ref_stats = profiler.stats(ref)
    ref_delta = rolling_deltas(ref_stats, WINDOW)
    train_vectors = {"fixed": ref_stats, "rolling": ref_delta}
    rules = {m: BatchRuleDetector().fit(v) for m, v in train_vectors.items()}
    tests = StatTestDetector().fit(ref)

    scenarios = [{"name": "no_drift", "type": "none"}] + cfg["scenarios"]
    metrics, alarms = [], []
    for seed in args.seeds:
        ml = {(mode, n): BatchMLDetector(make_model(n, seed, **p)).fit(train_vectors[mode])
              for mode in MODES for n, p in ML_PARAMS.items()}
        control = {}
        for sc in scenarios:                       # no_drift runs first and becomes the paired control
            if sc["type"] == "none":
                data = test
                labels = pd.DataFrame({"_batch_id": sorted(test["_batch_id"].unique())}).assign(drifted=0)
            else:
                res = apply_drift(test, {**sc, "start_batch": cfg["start_batch"]}, rng(seed))
                data, labels = res.df, res.batch_labels
            stats = profiler.stats(data)
            vectors = {"fixed": stats,
                       "rolling": rolling_deltas(pd.concat([ref_stats, stats]), WINDOW).loc[stats.index]}
            for mode in MODES:
                decisions = {"rules_gx": rules[mode].predict(vectors[mode])[:2]}
                decisions["stat_tests"] = (tests.predict(data)[:2] if mode == "fixed"
                                           else StatTestDetector().predict_rolling(ref, data, WINDOW)[:2])
                for n in ML_PARAMS:
                    decisions[n] = ml[(mode, n)].predict(vectors[mode])
                for method, (a, score) in decisions.items():
                    if sc["type"] == "none":
                        control[(mode, method)] = (a, score)
                    ca, cs = control[(mode, method)]
                    m = batch_metrics(labels, a, score, ca, cs)
                    metrics.append({"seed": seed, "reference": mode, "scenario": sc["name"], "method": method, **m})
                    alarms.append(pd.DataFrame({"alarm": a, "score": score}).rename_axis("_batch_id").reset_index()
                                  .assign(seed=seed, reference=mode, scenario=sc["name"], method=method))
                print(f"seed={seed} {mode:7s} {sc['name']:20s} " + " ".join(
                    f"{k}={v[0].mean():.2f}" for k, v in decisions.items()), flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(metrics).to_csv(OUT / "metrics.csv", index=False)
    pd.concat(alarms).to_csv(OUT / "alarms.csv", index=False)
    write_json({"environment": environment_info(), "drift": cfg, "ml_params": ML_PARAMS, "min_rows": MIN_ROWS, "window": WINDOW,
                "reference_batches": len(ref_stats), "monitored_batches": test["_batch_id"].nunique()},
               OUT / "run_info.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, nargs="*", default=[1, 2, 3, 4, 5])
    main(p.parse_args())
