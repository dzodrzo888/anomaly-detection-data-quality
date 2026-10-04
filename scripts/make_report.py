"""Turn experiment outputs into the thesis tables (Markdown) and figures (PNG).

    python scripts/make_report.py

Reads results/track_a/*.csv and results/track_b/*.csv; writes results/tables/*.md and results/figures/*.png.
Every figure has a table with the same numbers (accessibility, and the thesis needs exact values).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from dq.config import FIGURES_DIR, RESULTS_DIR, TABLES_DIR  # noqa: E402

# Categorical slots in fixed order (validated: scripts/validate_palette.js, light mode).
COLORS = {"rules": "#2a78d6", "iforest": "#eb6834", "lof": "#1baf7a", "autoencoder": "#4a3aa7"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
LABEL = {"rules": "Rules (GX)", "iforest": "Isolation Forest", "lof": "LOF", "autoencoder": "Autoencoder"}
MAIN_RATE = 0.05

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "figure.dpi": 150, "savefig.bbox": "tight",
})


def mean_std(df: pd.DataFrame, keys: list[str], cols: list[str]) -> pd.DataFrame:
    g = df.groupby(keys)[cols]
    m, s = g.mean(), g.std().fillna(0)
    out = m.copy().astype(object)
    for c in cols:
        out[c] = [f"{a:.3f} ± {b:.3f}" if pd.notna(a) else "–" for a, b in zip(m[c], s[c])]
    return out.reset_index()


def save_table(df: pd.DataFrame, name: str, title: str) -> None:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    (TABLES_DIR / f"{name}.md").write_text(f"### {title}\n\n{df.to_markdown(index=False)}\n")


def method_label(r) -> str:
    if r["method"] == "rules":
        return r["variant"]
    return f"{r['method']} [{r['variant']}, {r['regime']}]"


# ---------------------------------------------------------------------------------------------- Track A
def track_a():
    m = pd.read_csv(RESULTS_DIR / "track_a" / "metrics.csv")
    rbt = pd.read_csv(RESULTS_DIR / "track_a" / "recall_by_type.csv")
    m["label"] = m.apply(method_label, axis=1)
    rbt["label"] = rbt.apply(method_label, axis=1)
    cols = ["precision", "recall", "f1", "roc_auc", "pr_auc", "best_f1_oracle", "seconds"]
    struct = m[(m["feature_set"].isin(["structural", "-"]))]

    # T1: main comparison at 5 %
    t1 = mean_std(struct[struct["rate"] == MAIN_RATE], ["label"], cols).sort_values("label")
    save_table(t1, "a1_main_comparison", f"Track A: all methods at {MAIN_RATE:.0%} contamination (mean ± sd over seeds)")

    # Representative configuration per ML model: tuned, best regime by mean PR-AUC at 5 %
    ml = struct[(struct["method"] != "rules") & (struct["rate"] == MAIN_RATE)]
    best = ml.groupby(["method", "variant", "regime"])["pr_auc"].mean().reset_index()
    best = best.loc[best.groupby("method")["pr_auc"].idxmax()]
    reps = {r["method"]: (r["variant"], r["regime"]) for _, r in best.iterrows()}

    def is_rep(df):
        keep = (df["method"] == "rules") & df["variant"].isin(["rules_det", "rules_det+modz"])
        for meth, (v, reg) in reps.items():
            keep |= (df["method"] == meth) & (df["variant"] == v) & (df["regime"] == reg)
        return keep & df["feature_set"].isin(["structural", "-"])

    # T2 + F1: recall per subtype (the heart of the thesis)
    r = rbt[is_rep(rbt) & (rbt["rate"] == MAIN_RATE)]
    t2 = r.groupby(["anomaly_type", "subtype", "label"])["recall"].mean().unstack("label").round(3)
    order = ["rules_det", "rules_det+modz"] + [l for l in t2.columns if l not in ("rules_det", "rules_det+modz")]
    t2 = t2[order].reset_index()
    save_table(t2, "a2_recall_by_subtype", f"Track A: recall per anomaly subtype at {MAIN_RATE:.0%} (mean over seeds)")
    sub = t2[t2["subtype"] != "ALL"]
    fig, ax = plt.subplots(figsize=(1.4 + 1.1 * len(order), 0.32 * len(sub) + 1.2))
    vals = sub[order].to_numpy(dtype=float)
    ax.imshow(vals, cmap="Blues", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(order)), [o.replace(" [", "\n[") for o in order], rotation=0, fontsize=7)
    ax.set_yticks(range(len(sub)), [f"{a} / {s}" for a, s in zip(sub["anomaly_type"], sub["subtype"])], fontsize=7)
    ax.grid(False)
    for i in range(vals.shape[0]):
        for j in range(vals.shape[1]):
            ax.text(j, i, f"{vals[i, j]:.2f}", ha="center", va="center", fontsize=6.5,
                    color="#ffffff" if vals[i, j] > 0.6 else INK)
    ax.set_title(f"Recall per anomaly subtype ({MAIN_RATE:.0%} contamination)", loc="left", color=INK)
    fig.savefig(FIGURES_DIR / "a2_recall_by_subtype.png")
    plt.close(fig)

    # T3 + F2: effect of contamination rate (PR-AUC for ML, F1 for rules)
    rep_all = struct[is_rep(struct)]
    t3 = mean_std(rep_all, ["label", "rate"], ["precision", "recall", "f1", "pr_auc"])
    save_table(t3, "a3_by_rate", "Track A: effect of the contamination rate (representative configurations)")
    fig, ax = plt.subplots(figsize=(6, 3.2))
    for lab, g in rep_all.groupby("label"):
        meth = g["method"].iloc[0]
        agg = g.groupby("rate")["f1"].agg(["mean", "std"])
        style = "--" if lab == "rules_det+modz" else "-"
        ax.errorbar(agg.index * 100, agg["mean"], yerr=agg["std"], color=COLORS[meth], lw=2, ls=style,
                    marker="o", ms=5, capsize=2, label=lab)
    ax.set_xlabel("Injected anomaly rate (%)")
    ax.set_ylabel("F1 at operating threshold")
    ax.set_ylim(0, 1)
    ax.set_xticks([1, 5, 10])
    ax.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1, 1))
    ax.set_title("F1 vs contamination rate", loc="left", color=INK)
    fig.savefig(FIGURES_DIR / "a3_f1_by_rate.png")
    plt.close(fig)

    # T4 + F3: training regime ablation (Decision D5)
    reg = struct[(struct["method"] != "rules") & (struct["rate"] == MAIN_RATE)]
    t4 = mean_std(reg, ["method", "variant", "regime"], ["roc_auc", "pr_auc", "f1"])
    save_table(t4, "a4_training_regime", f"Track A: training regime ablation at {MAIN_RATE:.0%}")
    tuned = reg[reg["variant"] == "tuned"].groupby(["method", "regime"])["pr_auc"].agg(["mean", "std"]).reset_index()
    regimes = ["clean", "contaminated", "transductive"]
    fig, ax = plt.subplots(figsize=(6, 3))
    w = 0.26
    for i, meth in enumerate(["iforest", "lof", "autoencoder"]):
        g = tuned[tuned["method"] == meth].set_index("regime").reindex(regimes)
        x = np.arange(len(regimes)) + (i - 1) * (w + 0.02)
        bars = ax.bar(x, g["mean"], w, yerr=g["std"], color=COLORS[meth], label=LABEL[meth], capsize=2)
        ax.bar_label(bars, fmt="%.2f", fontsize=6.5, color=INK2, padding=2)
    ax.set_xticks(range(len(regimes)), regimes)
    ax.set_ylabel("PR-AUC")
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, fontsize=7, ncol=3, loc="upper right")
    ax.set_title("What the model is trained on matters (tuned, 5 %)", loc="left", color=INK)
    fig.savefig(FIGURES_DIR / "a4_training_regime.png")
    plt.close(fig)

    # T5: feature ablation
    fa = m[(m["method"] != "rules") & (m["variant"] == "default") & (m["rate"] == MAIN_RATE)]
    t5 = mean_std(fa, ["method", "regime", "feature_set"], ["roc_auc", "pr_auc", "f1"])
    save_table(t5, "a5_feature_ablation", "Track A: structural features ablation (default hyperparameters)")

    # T6: cost
    t6 = struct[struct["rate"] == MAIN_RATE].groupby("label")[["seconds", "peak_mb"]].mean().round(2).reset_index()
    save_table(t6, "a6_runtime", "Track A: runtime and peak Python memory per run (60k test rows)")

    # Rule hits: which rule catches which subtype
    rh = pd.read_csv(RESULTS_DIR / "track_a" / "rule_hits.csv", header=[0, 1], index_col=0)
    rh = rh.loc[rh.max(axis=1) > 0.01]
    rh.columns = [f"{a}/{b}" for a, b in rh.columns]
    save_table(rh.round(2).reset_index().rename(columns={"index": "rule"}), "a7_rule_hits",
               "Share of each subtype (columns) flagged by each rule (rows), 5 %, seed 1; last column = clean rows")
    return reps


# ---------------------------------------------------------------------------------------------- Track B
def track_b():
    m = pd.read_csv(RESULTS_DIR / "track_b" / "metrics.csv")
    fa = m[m["scenario"] == "no_drift"].groupby(["reference", "method"])["false_alarm_rate"].agg(["mean", "std"])
    save_table(fa.round(3).reset_index(), "b1_false_alarms", "Track B: false-alarm rate on the no-drift control")
    d = m[m["scenario"] != "no_drift"]
    t = mean_std(d, ["reference", "scenario", "method"], ["attributable_rate", "paired_auc", "delay_weeks"])
    save_table(t, "b2_drift_detection", "Track B: drift detection vs paired no-drift control (mean ± sd over seeds)")

    methods = ["rules_gx", "stat_tests", "iforest", "lof", "autoencoder"]
    colors = {"rules_gx": COLORS["rules"], "stat_tests": "#eda100", "iforest": COLORS["iforest"],
              "lof": COLORS["lof"], "autoencoder": COLORS["autoencoder"]}
    for ref in ["fixed", "rolling"]:
        piv = d[d["reference"] == ref].groupby(["scenario", "method"])["paired_auc"].mean().unstack()[methods]
        fig, ax = plt.subplots(figsize=(7.5, 3.2))
        w = 0.15
        for i, meth in enumerate(methods):
            ax.bar(np.arange(len(piv)) + (i - 2) * (w + 0.01), piv[meth], w, color=colors[meth], label=meth)
        ax.axhline(0.5, color=INK2, lw=1, ls=":")
        ax.set_xticks(range(len(piv)), piv.index, rotation=30, ha="right", fontsize=7)
        ax.set_ylabel("Paired AUC (0.5 = no reaction)")
        ax.set_ylim(0, 1.05)
        ax.legend(frameon=False, fontsize=7, ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0))
        ax.set_title(f"Reaction to injected drift, {ref} reference", loc="left", color=INK, pad=22)
        fig.savefig(FIGURES_DIR / f"b2_paired_auc_{ref}.png")
        plt.close(fig)


if __name__ == "__main__":
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    if (RESULTS_DIR / "track_a" / "metrics.csv").exists():
        print("representative ML configurations:", track_a())
    if (RESULTS_DIR / "track_b" / "metrics.csv").exists():
        track_b()
    print("tables ->", TABLES_DIR, "\nfigures ->", FIGURES_DIR)
