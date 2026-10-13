"""Review extension (D18): on-load validation in the source services vs central validation at rest.

    python scripts/run_placement.py [--rate 0.05] [--seeds 1 2 3 4 5] [--configs injection_base.yaml ...]

Section 4.4 distinguishes checks run while data are loaded from checks run on the integrated data at rest.
The same rule suite is split by placement (dq.placement): each rule runs on load in the one service that owns
all its columns, or only centrally. Placements compared on the 2018 test period:

    onload_batch     service-local rules, run per weekly batch; uniqueness only within the batch
    onload_batch_fresh  + the purchase-to-load lag rule (`fresh`, timeliness), which needs no history
    onload_history   + the orders service checks keys against what it has already loaded (`hist`)
    onload_fresh     onload_history + `fresh`
    central_det      rules_det on the integrated table (the main baseline)
    central_all      rules_det + hist + fresh on the integrated table

On load, each batch is validated with the history of every batch loaded before it (2017 included).
Writes results/review/placement_{metrics,recall,where}.csv and placement_run_info.json.
"""
from __future__ import annotations

import argparse
import time

import pandas as pd

from dq.config import RESULTS_DIR, environment_info, write_json
from dq.etl import load_clean
from dq.evaluate import record_metrics, recall_by_type
from dq.experiment import get_dataset, make_split
from dq.placement import CENTRAL, SERVICES, rule_placement
from dq.rules import FAMILIES, RuleBaseline

OUT = RESULTS_DIR / "review"


def onload_hits(rules: RuleBaseline, split) -> tuple[pd.DataFrame, float]:
    """Validate the test period batch by batch, each with everything loaded before it as history."""
    parts, secs, history = [], 0.0, split.train_dirty
    for batch_id, batch in split.test.groupby("_batch_id", sort=True):
        batch = batch.reset_index(drop=True)
        _, hits, info = rules.predict(batch, history=history)
        parts.append(hits)
        secs += info["validation_seconds"]
        history = pd.concat([history, batch], ignore_index=True)
    return pd.concat(parts), secs


def placements(central: pd.DataFrame, onload: pd.DataFrame) -> dict[str, pd.Series]:
    where = {r: rule_placement(r) for r in central.columns}
    det = [r for r in central.columns if r.split(":")[0] not in FAMILIES]
    local = [r for r in det if where[r] != CENTRAL]
    hist, fresh = "hist:order_id+order_item_id", "fresh:load_lag"
    out = {"onload_batch": onload[local].any(axis=1)}
    out["onload_batch_fresh"] = out["onload_batch"] | onload[fresh]
    out["onload_history"] = out["onload_batch"] | onload[hist]
    out["onload_fresh"] = out["onload_history"] | onload[fresh]
    out["central_det"] = central[det].any(axis=1)
    out["central_all"] = out["central_det"] | central[hist] | central[fresh]
    return out


def where_detectable(central: pd.DataFrame, onload: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Per anomaly row: the first place it can be caught (a source service on load, central, or nowhere)."""
    where = {r: rule_placement(r) for r in central.columns}
    det = [r for r in central.columns if r.split(":")[0] not in FAMILIES]
    lab = labels[labels["_row_id"].isin(central.index)].set_index("_row_id")
    first = pd.Series("not detected", index=lab.index)
    caught_central = central.loc[lab.index, det + ["hist:order_id+order_item_id", "fresh:load_lag"]].any(axis=1)
    first[caught_central] = "central only"
    onload_rules = [r for r in det if where[r] != CENTRAL] + ["hist:order_id+order_item_id", "fresh:load_lag"]
    for service in reversed(SERVICES):          # a row caught by several services is reported under the first
        cols = [r for r in onload_rules if where[r] == service]
        first[onload.loc[lab.index, cols].any(axis=1)] = service
    return lab.assign(first_detectable=first).reset_index()


def main(a):
    clean = load_clean()
    rules = RuleBaseline().fit(make_split(clean, clean, clean.iloc[:0][["_row_id"]]).train_clean)
    metrics, recall, where_rows, info = [], [], [], {}
    for cfg in a.configs:
        for seed in a.seeds:
            dirty, labels = get_dataset(clean, a.rate, seed, cfg)
            split = make_split(clean, dirty, labels)
            t0 = time.perf_counter()
            _, central, cinfo = rules.predict(split.test, history=split.train_dirty)
            onload, osecs = onload_hits(rules, split)
            onload = onload.loc[central.index]
            key = {"config": cfg.removesuffix(".yaml"), "rate": a.rate, "seed": seed}
            for name, pred in placements(central, onload).items():
                p = pred.loc[split.test["_row_id"]].to_numpy().astype(int)
                metrics.append({**key, "placement": name, **record_metrics(split.y_test, p)})
                recall.append(recall_by_type(split.test["_row_id"], p, labels).assign(**key, placement=name))
            where_rows.append(where_detectable(central, onload, labels).assign(**key))
            info[f"{cfg}:{seed}"] = {"central_validation_seconds": cinfo["validation_seconds"],
                                     "onload_validation_seconds": osecs,
                                     "n_batches": int(split.test["_batch_id"].nunique()),
                                     "total_seconds": time.perf_counter() - t0}
            print(cfg, seed, {m["placement"]: round(m["f1"], 3) for m in metrics[-6:]}, flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(metrics).to_csv(OUT / "placement_metrics.csv", index=False)
    pd.concat(recall, ignore_index=True).to_csv(OUT / "placement_recall.csv", index=False)
    pd.concat(where_rows, ignore_index=True).to_csv(OUT / "placement_where.csv", index=False)
    rule_map = {r: rule_placement(r) for r in central.columns}
    write_json({"environment": environment_info(), "args": vars(a), "timing": info, "rule_placement": rule_map,
                "freshness": rules.profile["freshness"]}, OUT / "placement_run_info.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rate", type=float, default=0.05)
    p.add_argument("--seeds", type=int, nargs="*", default=[1, 2, 3, 4, 5])
    p.add_argument("--configs", nargs="*", default=["injection_base.yaml", "injection_heldout.yaml"])
    main(p.parse_args())
