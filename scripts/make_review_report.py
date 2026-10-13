"""Tables (and two figures) for the review extensions, from results/review/ (scripts/run_review.py,
scripts/scale_test.py, scripts/tune.py --holdout, scripts/tune_rules.py).

    python scripts/make_review_report.py

Writes results/tables/r*.md and results/figures/r*.png. Original tables (a*, b*) are not touched.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from dq.config import CONFIG_DIR, FIGURES_DIR, RESULTS_DIR, TABLES_DIR  # noqa: E402

REV = RESULTS_DIR / "review"
MAIN = 0.05
COLORS = {"rules": "#2a78d6", "iforest": "#eb6834", "lof": "#1baf7a", "autoencoder": "#4a3aa7"}
INK2, GRID = "#52514e", "#e4e3df"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True, "figure.dpi": 150,
                     "savefig.bbox": "tight", "axes.edgecolor": INK2})
RULE_KEY = ["rules_det", "rules_det+logz", "rules_det+logmodz", "rules_det+hist", "rules_det+ctx",
            "rules_det+burst", "rules_ext"]


def label(r) -> str:
    if r["method"] == "rules":
        return r["variant"]
    return f"{r['method']} [{r['variant']}, {r['regime']}, {r['feature_set']}]"


def ms(df, keys, cols):
    g = df.groupby(keys, sort=False)[cols]
    m, s = g.mean(), g.std().fillna(0)
    out = m.astype(object)
    for c in cols:
        out[c] = [f"{a:.3f} ± {b:.3f}" if pd.notna(a) else "–" for a, b in zip(m[c], s[c])]
    return out.reset_index()


def save(df: pd.DataFrame, name: str, title: str, note: str = "") -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    body = df.to_markdown(index=False) if isinstance(df, pd.DataFrame) else df
    (TABLES_DIR / f"{name}.md").write_text(f"### {title}\n\n{body}\n" + (f"\n{note}\n" if note else ""))
    print("wrote", name)


def load(name):
    m = pd.read_csv(REV / f"{name}_metrics.csv")
    r = pd.read_csv(REV / f"{name}_recall.csv")
    for d in (m, r):
        d["label"] = d.apply(label, axis=1)
    return m, r


def recall_table(r, labels_order, types=None):
    if types:
        r = r[r["anomaly_type"].isin(types)]
    t = r.groupby(["anomaly_type", "subtype", "label"])["recall"].mean().unstack("label").round(3)
    return t[[c for c in labels_order if c in t.columns]].reset_index()


# --------------------------------------------------------------------------------------------- tables
def r1_rules():
    m, r = load("rules")
    t = m.groupby(["variant", "rate"])["f1"].agg(["mean", "std"])
    t = pd.Series([f"{a:.3f} ± {b:.3f}" for a, b in zip(t["mean"], t["std"])], index=t.index).unstack("rate")
    t.columns = [f"F1 @ {c:.0%}" for c in t.columns]
    pr = ms(m[m["rate"] == MAIN], ["variant"], ["precision", "recall"]).set_index("variant")
    t = pr.join(t).reset_index()
    order = ["rules_det", "rules_det+zscore", "rules_det+logz", "rules_det+modz", "rules_det+logmodz",
             "rules_det+iqr", "rules_det+logiqr", "rules_det+hist", "rules_det+ctx", "rules_det+burst",
             "rules_ext", "rules_ext+logmodz"]
    t = t.set_index("variant").loc[order].reset_index()
    tr = yaml.safe_load((CONFIG_DIR / "tuned_rules.yaml").read_text())
    save(t, "r1_rule_variants", "Review: rule baseline variants (precision/recall at 5 %, F1 at every rate; mean ± sd, 5 seeds)",
         f"Extra-rule parameters selected on the seed-0 injection (scripts/tune_rules.py): {tr}. "
         "rules_det is identical to table a1 (max |difference| = 0).")
    save(recall_table(r[r["rate"] == MAIN], RULE_KEY), "r1b_rule_variants_by_subtype",
         "Review: recall per subtype of the rule variants at 5 % (mean over seeds)")


def r2_raw():
    a = pd.read_csv(RESULTS_DIR / "track_a" / "metrics.csv")
    a = a[a["method"] != "rules"]
    raw, rr = load("raw")
    both = pd.concat([a, raw], ignore_index=True)
    sub = both[(both["rate"] == MAIN) & (both["variant"] == "default")]
    t = ms(sub, ["method", "regime", "feature_set"], ["roc_auc", "pr_auc", "f1"])
    t["feature_set"] = pd.Categorical(t["feature_set"], ["structural", "base", "raw"])
    t = t.sort_values(["method", "regime", "feature_set"])
    save(t, "r2_raw_feature_ablation", "Review: feature ablation incl. the domain-free `raw` set (default parameters, 5 %)",
         "structural/base rows are from results/track_a (table a5); raw = numbers, weekday and hour of each timestamp, frequency-encoded "
         "categories and null flags only (no durations, ratios, category-relative price or structural flags).")
    reps = [("autoencoder", "clean"), ("lof", "clean"), ("iforest", "transductive")]
    sel = both[both["variant"] == "tuned"]
    keep = pd.concat([sel[(sel["method"] == n) & (sel["regime"] == g)] for n, g in reps])
    t2 = ms(keep[keep["rate"] == MAIN], ["method", "regime", "feature_set"], ["roc_auc", "pr_auc", "f1"])
    save(t2, "r2b_raw_tuned", "Review: representative (tuned) configurations, structural vs raw features, 5 %")
    ra = pd.read_csv(RESULTS_DIR / "track_a" / "recall_by_type.csv")
    ra["label"] = ra.apply(lambda x: label({**x, "feature_set": x["feature_set"]}), axis=1)
    rec = pd.concat([ra, rr], ignore_index=True)
    rec = rec[(rec["rate"] == MAIN) & (rec["variant"] == "tuned")]
    cols = [f"{n} [tuned, {g}, {f}]" for n, g in reps for f in ("structural", "raw")]
    save(recall_table(rec, cols), "r2c_raw_by_subtype", "Review: recall per subtype, structural vs raw features (tuned, 5 %)")


def _ml_cols(r):
    return sorted([c for c in r["label"].unique() if not c.startswith("rules")])


def r3_heldout():
    m, r = load("heldout")
    keep = RULE_KEY + _ml_cols(m)
    t = ms(m[m["label"].isin(keep)], ["label"], ["precision", "recall", "f1", "pr_auc"])
    t = t.set_index("label").loc[[k for k in keep if k in set(t["label"])]].reset_index()
    save(t, "r3_heldout_overall", "Review: held-out anomaly types included (5 %, 30 % of anomalies are held-out types)")
    save(recall_table(r, keep, ["novel"]), "r3b_heldout_by_subtype",
         "Review: recall on the held-out anomaly types (no rule or feature was written for them)")


def r4_subtle():
    m, r = load("subtle")
    keep = ["rules_det", "rules_det+modz", "rules_det+logmodz", "rules_det+burst", "rules_ext"] + _ml_cols(m)
    rr = r[(r["anomaly_type"] == "outlier") & (r["subtype"] == "collective")]
    t = rr.groupby("label")["recall"].agg(["mean", "std"]).round(3).reset_index()
    t = t.set_index("label").loc[[k for k in keep if k in set(t["label"])]].reset_index()
    t.columns = ["method", "collective recall (mean)", "sd"]
    base = pd.read_csv(REV / "rules_recall.csv").query("rate == @MAIN and subtype == 'collective'")
    b = base.groupby("variant")["recall"].mean().round(3)
    ra = pd.read_csv(RESULTS_DIR / "track_a" / "recall_by_type.csv")
    rw = pd.read_csv(REV / "raw_recall.csv")
    ml = pd.concat([ra, rw]).query("rate == @MAIN and subtype == 'collective' and method != 'rules'").copy()
    ml["label"] = ml.apply(label, axis=1)
    b = pd.concat([b, ml.groupby("label")["recall"].mean().round(3)])
    t["recall with strong bursts (x1.8-2.6, main grid)"] = t["method"].map(b)
    save(t, "r4_subtle_collective", "Review: subtle collective outliers (freight x1.2-1.5 in bursts of 25), 5 %")


def r5_natural():
    m, r = load("natural")
    keep = ["rules_det", "rules_ext"] + _ml_cols(m)
    t = ms(m[m["label"].isin(keep)], ["label"], ["precision", "recall", "f1", "roc_auc", "pr_auc"])
    t = t.set_index("label").loc[[k for k in keep if k in set(t["label"])]].reset_index()
    info = yaml.safe_load(open(REV / "natural_run_info.json"))
    save(t, "r5_natural_overall",
         f"Review: the real anomalies removed from Olist ({info['n_anomalous']} of {info['n_test']} rows in 2018)",
         "Circularity caveat: the clean reference was defined by these same conditions and the rules check them, "
         "so rule recall here is high by construction. The ML rows are the informative part. "
         "'contaminated' = trained on the uncleaned 2017 history.")
    save(recall_table(r, keep, ["natural"]), "r5b_natural_by_reason", "Review: recall per natural anomaly class (cleaning reason)")


def r6_holdout():
    hold = yaml.safe_load((CONFIG_DIR / "tuned_params_holdout.yaml").read_text())
    orig = yaml.safe_load((CONFIG_DIR / "tuned_params.yaml").read_text())
    rows = [{"model": n, "regime": g, "tuned on 2018 seed-0 (original)": orig[n][g], "tuned on 2017 holdout": hold[n][g],
             "same": orig[n][g] == hold[n][g]} for n in orig for g in orig[n]]
    t = pd.DataFrame(rows)
    a = pd.read_csv(RESULTS_DIR / "track_a" / "metrics.csv")
    a = a[(a["variant"] == "tuned") & (a["feature_set"] == "structural")]
    path = REV / "holdout_metrics.csv"
    if path.exists():
        h = pd.read_csv(path)
        both = pd.concat([a.merge(h[["method", "regime"]].drop_duplicates()), h])
        cmp = ms(both, ["rate", "method", "regime", "variant"], ["roc_auc", "pr_auc", "f1"])
        body = t.to_markdown(index=False) + "\n\nMetrics where the selection differs (mean ± sd, 5 seeds):\n\n" + \
            cmp.to_markdown(index=False)
    else:
        body = t.to_markdown(index=False)
    save(body, "r6_holdout_tuning", "Review: hyperparameters selected without touching 2018 (tune.py --holdout)",
         "LOF [clean]: the holdout selection (k = 20) is the default configuration, already reported in table a1.")


def r7_scale():
    s = pd.read_csv(REV / "scale_rules.csv")
    s["seconds_median_of_3"] = s["seconds_median_of_3"].round(3)
    s["rows_per_second"] = s["rows_per_second"].round(0).astype(int)
    ml = pd.read_csv(REV / "scale_ml.csv").round(2)
    save(s.to_markdown(index=False) + "\n\nML detectors (fit on n jittered training rows, score the 10x test set):\n\n"
         + ml.to_markdown(index=False), "r7_scale",
         "Review: scaling on one machine (DuckDB SQL vs Great Expectations vs ML)",
         "Rules: flagged rows scale exactly with the replication factor (checked), so the SQL is correct at every size.")
    fig, ax = plt.subplots(figsize=(4.6, 3.0))
    for eng, g in s.groupby("engine"):
        ax.plot(g["rows"], g["seconds_median_of_3"], marker="o", label=eng.replace("_", " "),
                color=COLORS["rules"] if eng == "duckdb_sql" else INK2)
    for name, g in ml.groupby("model"):
        ax.plot(g["train_rows"], g["fit_seconds"], marker="s", ls="--", label=f"{name} fit", color=COLORS[name])
    ax.set_xscale("log"), ax.set_yscale("log")
    ax.set_xlabel("rows"), ax.set_ylabel("seconds")
    ax.legend(frameon=False, fontsize=7)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES_DIR / "r7_scale.png")
    plt.close(fig)


def r8_heldout_figure():
    _, r = load("heldout")
    r = r[(r["anomaly_type"] == "novel") & (r["subtype"] != "ALL")]
    labs = ["rules_ext", "autoencoder [tuned, clean, structural]", "lof [tuned, clean, structural]",
            "iforest [tuned, transductive, structural]"]
    t = r[r["label"].isin(labs)].groupby(["subtype", "label"])["recall"].mean().unstack("label")[labs]
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    w = 0.2
    for i, l in enumerate(labs):
        meth = "rules" if l.startswith("rules") else l.split(" ")[0]
        ax.bar([x + i * w for x in range(len(t))], t[l], w, label=l.split(",")[0].replace(" [tuned", ""),
               color=COLORS[meth])
    ax.set_xticks([x + 1.5 * w for x in range(len(t))], t.index, rotation=20, ha="right")
    ax.set_ylabel("recall"), ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=7, ncol=2)
    fig.savefig(FIGURES_DIR / "r8_heldout_recall.png")
    plt.close(fig)


def r8_bigquery_ml():
    d = RESULTS_DIR / "bigquery_ml"
    m = pd.read_csv(d / "metrics.csv")
    cols = ["engine", "model", "n_features", "precision", "recall", "f1", "flag_rate", "roc_auc", "pr_auc",
            "spearman_vs_local", "flag_agreement_vs_local"]
    t = m[cols].round(3)
    r = pd.read_csv(d / "recall_by_type.csv")
    r["method"] = r["engine"] + ": " + r["model"]
    rt = r[r["subtype"] != "ALL"].pivot_table(index=["anomaly_type", "subtype"], columns="method",
                                              values="recall").round(3).reset_index()
    sc = pd.read_csv(d / "scale_bigquery.csv")
    job = yaml.safe_load((ROOT_BUNDLE / "results" / "job_info.yaml").read_text()) if ROOT_BUNDLE.exists() else {}
    jt = pd.DataFrame([{"job": k, "seconds": v.get("duration_s", v.get("seconds")),
                        "GB processed": round((v.get("bytes_processed") or 0) / 1e9, 3), "slot_ms": v.get("slot_ms")}
                       for k, v in job.items()])
    body = (t.to_markdown(index=False) + "\n\nRecall per subtype:\n\n" + rt.to_markdown(index=False)
            + "\n\nRule SQL on replicated data inside BigQuery:\n\n" + sc.to_markdown(index=False)
            + ("\n\nBigQuery jobs (uncached):\n\n" + jt.to_markdown(index=False) if len(jt) else ""))
    save(body, "r8_bigquery_ml", "Review: BigQuery ML vs the local autoencoder (5 %, seed 1) and the rules at 10x / 100x in BigQuery",
         "Both engines use the 26 features that vary in clean training (BigQuery ML standardises every column; "
         "constant columns cannot be passed). The all-feature local model is the main-grid configuration, for context. "
         "First attempt with a variance floor on constant columns: results/bigquery_ml/attempt1_variance_floor/.")


PLACEMENTS = ["onload_batch", "onload_batch_fresh", "onload_history", "onload_fresh", "central_det", "central_all"]
WHERE = ["src_orders", "src_payments", "src_catalog", "src_customers", "central only", "not detected"]


def r9_placement():
    """D18: the same rules on load in the source services vs centrally (scripts/run_placement.py)."""
    m = pd.read_csv(REV / "placement_metrics.csv")
    r = pd.read_csv(REV / "placement_recall.csv")
    w = pd.read_csv(REV / "placement_where.csv")
    overall = ms(m, ["config", "placement"], ["precision", "recall", "f1", "flag_rate"])
    overall["placement"] = pd.Categorical(overall["placement"], PLACEMENTS)
    overall = overall.sort_values(["config", "placement"])
    rt = (r[r["subtype"] != "ALL"].groupby(["config", "anomaly_type", "subtype", "placement"])["recall"].mean()
          .unstack("placement").round(3))
    rt = rt[[c for c in PLACEMENTS if c in rt.columns]].reset_index()
    share = pd.crosstab([w["config"], w["anomaly_type"], w["subtype"]], w["first_detectable"], normalize="index")
    share = share[[c for c in WHERE if c in share.columns]].round(3).reset_index()
    tot = w.groupby("config")["first_detectable"].value_counts(normalize=True).unstack().round(3)
    tot = tot[[c for c in WHERE if c in tot.columns]].reset_index()
    body = (overall.to_markdown(index=False) + "\n\nRecall per subtype:\n\n" + rt.to_markdown(index=False)
            + "\n\nWhere each anomaly can first be caught (share of the subtype's rows, 5 seeds pooled):\n\n"
            + share.to_markdown(index=False) + "\n\nAll anomalies:\n\n" + tot.to_markdown(index=False))
    save(body, "r9_placement", "Review: validation on load in the source services vs central validation at rest (5 %, 5 seeds)",
         "onload_*: each rule runs in the one service that owns all its columns, per weekly batch, with everything "
         "loaded before as history; rules needing another service's data run only centrally. `fresh` = purchase-to-"
         "load lag inside the clean 2017 range; `hist` = key already loaded in an earlier batch. "
         "'central only' = caught by the central rules (incl. hist and fresh) but by no on-load rule.")


ROOT_BUNDLE = RESULTS_DIR.parent / "exports" / "bigquery_ml_bundle"


if __name__ == "__main__":
    for f in (r1_rules, r2_raw, r3_heldout, r4_subtle, r5_natural, r6_holdout, r7_scale, r8_heldout_figure,
              r8_bigquery_ml, r9_placement):
        try:
            f()
        except FileNotFoundError as e:
            print(f"skip {f.__name__}: {e}")
