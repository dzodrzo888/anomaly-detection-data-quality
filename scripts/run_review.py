"""Review extensions of Track A (docs/decisions.md D11-D16). One sub-command per experiment:

    python scripts/run_review.py rules       # all rule variants on the main grid (3 rates x 5 seeds)
    python scripts/run_review.py raw         # ML with the domain-free `raw` feature set (ablation)
    python scripts/run_review.py heldout     # held-out anomaly types nobody wrote a rule or feature for
    python scripts/run_review.py subtle      # subtle collective outliers (freight x1.2-1.5)
    python scripts/run_review.py natural     # the real anomalies removed from Olist (docs/natural_issues.md)
    python scripts/run_review.py holdout     # ML with hyperparameters tuned on 2017 only (tune.py --holdout)
    python scripts/run_review.py all
    python scripts/run_review.py raw --models lof   # rerun only these models, merge into the existing files

Writes results/review/<experiment>_metrics.csv and <experiment>_recall.csv. The original results in
results/track_a/ are not touched; `rules_det` is unchanged and reproduces them exactly.
"""
from __future__ import annotations

import argparse
import time

import pandas as pd

from dq.config import RESULTS_DIR, STUDY_END, TRAIN_END, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.evaluate import recall_by_type, record_metrics
from dq.experiment import Split, get_dataset, make_split, run_model
from dq.rules import RuleBaseline, load_source_reference

OUT = RESULTS_DIR / "review"
CFG = load_yaml("experiment_base.yaml")
TUNED = load_yaml("tuned_params.yaml")
Q = CFG["threshold_quantile"]
SEEDS = CFG["seeds"]
# Representative configuration per model = best regime by PR-AUC in the main results (table a1).
REPS = [("autoencoder", "clean"), ("lof", "clean"), ("iforest", "transductive"), ("iforest", "contaminated")]
ONLY: list[str] | None = None   # --models: rerun only these ML models (rules skipped) and merge


class Recorder:
    def __init__(self, name: str):
        self.name, self.metrics, self.recall = name, [], []

    def add(self, key: dict, split: Split, labels: pd.DataFrame, pred, score=None, extra: dict | None = None):
        m = record_metrics(split.y_test, pred, score)
        self.metrics.append({**key, **m, **(extra or {})})
        self.recall.append(recall_by_type(split.test["_row_id"], pred, labels).assign(**key))
        return m

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        new = {"metrics": pd.DataFrame(self.metrics), "recall": pd.concat(self.recall, ignore_index=True)}
        for kind, df in new.items():
            path = OUT / f"{self.name}_{kind}.csv"
            if ONLY and path.exists():   # keep every row of the models that were not rerun
                old = pd.read_csv(path)
                df = pd.concat([old[~old["method"].isin(ONLY)], df], ignore_index=True)
            df.to_csv(path, index=False)


def fitted_rules(clean: pd.DataFrame, sources: dict) -> RuleBaseline:
    return RuleBaseline().fit(make_split(clean, clean, clean.iloc[:0][["_row_id"]]).train_clean, sources)


def run_rules(rec: Recorder, rules: RuleBaseline, split: Split, labels: pd.DataFrame, key: dict) -> None:
    if ONLY:
        return
    t0 = time.perf_counter()
    preds, _, _ = rules.predict(split.test, history=split.train_dirty)
    secs = time.perf_counter() - t0
    for variant, pred in preds.items():
        rec.add({**key, "method": "rules", "variant": variant, "regime": "-", "feature_set": "-"},
                split, labels, pred.loc[split.test["_row_id"]].to_numpy(), extra={"seconds": secs})


def run_ml(rec: Recorder, split: Split, labels: pd.DataFrame, key: dict, seed: int,
           configs: list[tuple[str, str]], feature_sets: list[str], variants=("tuned",)) -> None:
    for name, regime in configs:
        if ONLY and name not in ONLY:
            continue
        for variant in variants:
            params = TUNED[name][regime] if variant == "tuned" else CFG["models"][name]["default"]
            for fset in feature_sets:
                out = run_model(name, params, split, regime, fset, seed, Q)
                k = {**key, "method": name, "variant": variant, "regime": regime, "feature_set": fset}
                m = rec.add(k, split, labels, out["pred"], out["score"],
                            {"seconds": out["seconds"], "n_features": out["n_features"], "params": str(params)})
                print(f"  {name:12s} {variant:8s} {regime:13s} {fset:10s} f1={m['f1']:.3f} "
                      f"pr={m['pr_auc']:.3f} roc={m['roc_auc']:.3f}", flush=True)


# ------------------------------------------------------------------------------------------- experiments
def exp_rules(clean, sources):
    """All rule variants (old and new) on the main grid; rules_det must equal results/track_a."""
    rec, rules = Recorder("rules"), fitted_rules(clean, sources)
    for rate in CFG["rates"]:
        for seed in SEEDS:
            dirty, labels = get_dataset(clean, rate, seed, CFG["injection_config"])
            run_rules(rec, rules, make_split(clean, dirty, labels), labels, {"rate": rate, "seed": seed})
            print(f"rules rate={rate} seed={seed}", flush=True)
    rec.save()
    return {"rule_profile": rules.summary_profile()}


def exp_raw(clean, sources):
    """Feature ablation without domain knowledge: raw vs structural/base (structural rows come from track_a)."""
    rec = Recorder("raw")
    for rate in CFG["rates"]:
        for seed in SEEDS:
            dirty, labels = get_dataset(clean, rate, seed, CFG["injection_config"])
            split = make_split(clean, dirty, labels)
            print(f"raw rate={rate} seed={seed}", flush=True)
            # main configs at every rate; all regimes with default params at 5 % (as table a5)
            run_ml(rec, split, labels, {"rate": rate, "seed": seed}, seed, REPS, ["raw"])
            if rate == CFG["tuning_rate"]:
                allreg = [(n, r) for n in CFG["models"] for r in CFG["regimes"]]
                run_ml(rec, split, labels, {"rate": rate, "seed": seed}, seed, allreg, ["raw"], ("default",))
    rec.save()
    return {}


def _injected_experiment(name: str, config: str, clean, sources, feature_sets):
    rec, rules = Recorder(name), fitted_rules(clean, sources)
    rate = CFG["tuning_rate"]
    for seed in SEEDS:
        dirty, labels = get_dataset(clean, rate, seed, config)
        split = make_split(clean, dirty, labels)
        key = {"rate": rate, "seed": seed}
        run_rules(rec, rules, split, labels, key)
        print(f"{name} seed={seed} rules done", flush=True)
        run_ml(rec, split, labels, key, seed, REPS, feature_sets)
    rec.save()
    return {"injection": load_yaml(config)}


def exp_heldout(clean, sources):
    return _injected_experiment("heldout", "injection_heldout.yaml", clean, sources, ["structural", "raw"])


def exp_subtle(clean, sources):
    return _injected_experiment("subtle", "injection_subtle_collective.yaml", clean, sources, ["structural", "raw"])


def natural_split(clean: pd.DataFrame) -> tuple[Split, pd.DataFrame, pd.DataFrame]:
    """Test = the 2018 study window of the central table BEFORE cleaning; labels = the cleaning reasons."""
    from dq.ingest import connect
    con = connect(read_only=True)
    try:
        central = con.sql("SELECT * FROM warehouse.fact_order_items").df()
        removed = con.sql("SELECT _row_id, reason FROM warehouse.clean_removal_log").df()
    finally:
        con.close()
    central = central[clean.columns]
    removed = removed[removed["reason"] != "outside_study_window"]
    in_test = (central["_batch_id"] >= TRAIN_END) & (central["_batch_id"] < STUDY_END)
    in_train = (central["_batch_id"] < TRAIN_END) & (central["_batch_id"] >= "2017-01-01")
    test = central[in_test].reset_index(drop=True)
    labels = (removed[removed["_row_id"].isin(test["_row_id"])]
              .assign(anomaly_type="natural", column=None).rename(columns={"reason": "subtype"})
              [["_row_id", "anomaly_type", "subtype", "column"]])
    train_raw = central[in_train].reset_index(drop=True)   # the uncleaned 2017 history
    split = Split(train_clean=clean[clean["_batch_id"] < TRAIN_END].reset_index(drop=True),
                  train_dirty=train_raw, test=test, labels=labels,
                  y_test=test["_row_id"].isin(labels["_row_id"]).to_numpy().astype(int))
    return split, labels, train_raw


def exp_natural(clean, sources):
    """Real anomalies. Caveat (circularity): the rules check the same conditions that defined the cleaning."""
    rec, rules = Recorder("natural"), fitted_rules(clean, sources)
    split, labels, _ = natural_split(clean)
    print(f"natural: {len(split.test)} test rows, {split.y_test.sum()} anomalous", flush=True)
    run_rules(rec, rules, split, labels, {"rate": float(split.y_test.mean()), "seed": 0})
    # "contaminated" here = the uncleaned 2017 history (realistic: nobody cleaned it by hand)
    configs = [("autoencoder", "clean"), ("lof", "clean"), ("iforest", "transductive"),
               ("autoencoder", "contaminated"), ("lof", "contaminated"), ("iforest", "contaminated")]
    for seed in SEEDS:
        run_ml(rec, split, labels, {"rate": float(split.y_test.mean()), "seed": seed}, seed, configs,
               ["structural", "raw"])
    rec.save()
    return {"n_test": len(split.test), "n_anomalous": int(split.y_test.sum())}


def exp_holdout(clean, sources):
    """Every (model, regime) whose holdout-tuned parameters differ from the original tuning, all rates."""
    global TUNED
    hold = load_yaml("tuned_params_holdout.yaml")
    changed = [(n, r) for n in hold for r in hold[n] if hold[n][r] != TUNED[n][r]]
    print("changed:", changed, flush=True)
    rec, original = Recorder("holdout"), TUNED
    try:
        TUNED = hold
        for rate in CFG["rates"]:
            for seed in SEEDS:
                dirty, labels = get_dataset(clean, rate, seed, CFG["injection_config"])
                print(f"holdout rate={rate} seed={seed}", flush=True)
                run_ml(rec, make_split(clean, dirty, labels), labels, {"rate": rate, "seed": seed}, seed,
                       changed, ["structural"])
    finally:
        TUNED = original
    for m in rec.metrics:
        m["variant"] = "tuned_holdout"
    for r in rec.recall:
        r["variant"] = "tuned_holdout"
    rec.save()
    return {"tuned_holdout": hold, "changed": changed}


EXPERIMENTS = {"rules": exp_rules, "raw": exp_raw, "heldout": exp_heldout, "subtle": exp_subtle,
               "natural": exp_natural, "holdout": exp_holdout}


def main(args):
    global ONLY
    ONLY = args.models
    clean = load_clean()
    sources = load_source_reference()
    names = [n for n in EXPERIMENTS if n != "holdout"] if "all" in args.experiments else args.experiments
    for name in names:
        t0 = time.perf_counter()
        info = EXPERIMENTS[name](clean, sources)
        write_json({"environment": environment_info(), "experiment": name, "tuned": TUNED,
                    "tuned_rules": load_yaml("tuned_rules.yaml"), "seconds": time.perf_counter() - t0, **info},
                   OUT / f"{name}_run_info.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("experiments", nargs="+", choices=list(EXPERIMENTS) + ["all"])
    p.add_argument("--models", nargs="*", help="rerun only these ML models and merge into the existing results")
    main(p.parse_args())
