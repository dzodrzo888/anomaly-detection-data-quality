"""Track A: record-level comparison of the rule baseline and the three ML detectors.

    python scripts/run_track_a.py [--rates 0.05] [--seeds 1 2] [--models iforest lof] [--merge]

--merge (with --models): keep the existing rows of every other ML model and replace only the rerun ones.

Writes to results/track_a/:
    metrics.csv          one row per (rate, seed, method, variant, regime, feature_set)
    recall_by_type.csv   recall per anomaly type/subtype for the same keys
    rule_hits.csv        which rule caught which subtype (rate 0.05, first seed)
    run_info.json        library versions, configs, rule profile
"""
from __future__ import annotations

import argparse
import time

import pandas as pd

from dq.config import RESULTS_DIR, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.evaluate import record_metrics, recall_by_type
from dq.experiment import get_dataset, make_split, run_model
from dq.rules import RuleBaseline

OUT = RESULTS_DIR / "track_a"


def main(args):
    cfg = load_yaml("experiment_base.yaml")
    tuned = load_yaml("tuned_params.yaml") if (not args.no_tuned) else {}
    rates = args.rates or cfg["rates"]
    seeds = args.seeds or cfg["seeds"]
    models = args.models or list(cfg["models"])
    q = cfg["threshold_quantile"]
    clean = load_clean()

    rules = RuleBaseline()
    rules.fit(make_split(clean, clean, clean.iloc[:0][["_row_id"]]).train_clean)

    metrics, by_type = [], []
    OUT.mkdir(parents=True, exist_ok=True)
    previous = {f: pd.read_csv(OUT / f) for f in ("metrics.csv", "recall_by_type.csv")
                if args.merge and (OUT / f).exists()}
    for rate in rates:
        for seed in seeds:
            dirty, labels = get_dataset(clean, rate, seed, cfg["injection_config"])
            split = make_split(clean, dirty, labels)
            key = {"rate": rate, "seed": seed}

            # --- rule baseline ---------------------------------------------------------------
            t0 = time.perf_counter()
            preds, hits, info = rules.predict(split.test)
            secs = time.perf_counter() - t0
            for variant, pred in preds.items():
                p = pred.loc[split.test["_row_id"]].to_numpy()
                k = {**key, "method": "rules", "variant": variant, "regime": "-", "feature_set": "-"}
                metrics.append({**k, **record_metrics(split.y_test, p), "seconds": secs, "peak_mb": None})
                by_type.append(recall_by_type(split.test["_row_id"], p, labels).assign(**k))
            if rate == 0.05 and seed == seeds[0]:
                lab = labels.set_index("_row_id")
                h = hits.loc[hits.index.intersection(lab.index)]
                rh = h.join(lab[["anomaly_type", "subtype"]]).groupby(["anomaly_type", "subtype"]).mean()
                clean_ids = hits.index.difference(lab.index)
                rh.loc[("clean", "false_positive_rate"), :] = hits.loc[clean_ids].mean()
                rh.T.to_csv(OUT / "rule_hits.csv")
            print(f"rate={rate} seed={seed} rules done ({secs:.1f}s)", flush=True)

            # --- ML detectors --------------------------------------------------------------------
            fsets = [f for f in cfg["feature_sets"] if f == "structural" or rate in cfg["feature_ablation_rates"]]
            for name in models:
                for regime in cfg["regimes"]:
                    variants = {"default": cfg["models"][name]["default"]}
                    if name in tuned and regime in tuned[name]:
                        variants["tuned"] = tuned[name][regime]
                    for variant, params in variants.items():
                        for fset in fsets:
                            if fset == "base" and variant != "default":
                                continue
                            out = run_model(name, params, split, regime, fset == "structural", seed, q)
                            k = {**key, "method": name, "variant": variant, "regime": regime, "feature_set": fset}
                            m = record_metrics(split.y_test, out["pred"], out["score"])
                            metrics.append({**k, **m, "seconds": out["seconds"], "peak_mb": out["peak_mb"],
                                            "params": str(params)})
                            by_type.append(recall_by_type(split.test["_row_id"], out["pred"], labels).assign(**k))
                            print(f"  {name:12s} {variant:8s} {regime:13s} {fset:10s} "
                                  f"f1={m['f1']:.3f} roc={m['roc_auc']:.3f} pr={m['pr_auc']:.3f} "
                                  f"({out['seconds']:.1f}s)", flush=True)
            # checkpoint after every dataset
            save(pd.DataFrame(metrics), "metrics.csv", previous, args)
            save(pd.concat(by_type, ignore_index=True), "recall_by_type.csv", previous, args)

    write_json({"environment": environment_info(), "experiment": cfg, "tuned": tuned,
                "injection": load_yaml(cfg["injection_config"]), "rule_profile": rules.summary_profile()},
               OUT / "run_info.json")


def save(df: pd.DataFrame, name: str, previous: dict, args) -> None:
    if args.merge and name in previous:
        old = previous[name]
        keep = ~old["method"].isin(list(args.models or []) + ["rules"])   # rules are rerun every time
        df = pd.concat([old[keep], df], ignore_index=True)
    df.to_csv(OUT / name, index=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rates", type=float, nargs="*")
    p.add_argument("--seeds", type=int, nargs="*")
    p.add_argument("--models", nargs="*")
    p.add_argument("--no-tuned", action="store_true")
    p.add_argument("--merge", action="store_true")
    main(p.parse_args())
