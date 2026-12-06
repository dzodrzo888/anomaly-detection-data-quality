"""Review check for H3: why Isolation Forest misses contextual outliers.

Fits IF (tuned params, clean and contaminated regime, 5 %, seeds 1-5) on all 58 features and on three price
features only, and reports recall of contextual outliers at the 95th-percentile threshold.
Writes results/review/h3_iforest_features.csv.
"""
import numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
from dq.etl import load_clean
from dq.experiment import get_dataset, make_split
from dq.features import FeatureBuilder
from dq.models import make_model, training_scores
clean = load_clean()
res = []
for seed in [1,2,3,4,5]:
    dirty, labels = get_dataset(clean, 0.05, seed, "injection_base.yaml")
    sp = make_split(clean, dirty, labels)
    ctx = sp.test["_row_id"].isin(labels.loc[labels.subtype=="contextual","_row_id"]).to_numpy()
    for regime, fit_df in [("contaminated", sp.train_dirty), ("clean", sp.train_clean)]:
        fb = FeatureBuilder(structural=True).fit(fit_df)
        cols = fb.columns_
        Xf, Xt = fb.transform(fit_df), fb.transform(sp.test)
        for fs_name, idx in [("all58", list(range(len(cols)))),
                             ("price3", [cols.index(c) for c in ["num_price","drv_price_vs_category","freq_product_category"]])]:
            m = make_model("iforest", seed, max_samples=8192, n_estimators=100 if regime=="contaminated" else 300).fit(Xf[:, idx])
            thr = np.quantile(training_scores(m, Xf[:, idx]), 0.95)
            s = m.score(Xt[:, idx])
            # rank-based: share of contextual rows in top 5% of test scores
            res.append(dict(seed=seed, regime=regime, fs=fs_name, recall_ctx=float((s[ctx] > thr).mean()),
                            flag_rate=float((s > thr).mean())))
        if seed == 1 and regime == "contaminated":
            j = cols.index("drv_price_vs_category")
            print("drv_price_vs_category: contextual median", np.median(Xt[ctx, j]).round(2),
                  "| clean test p99", np.quantile(Xt[~ctx, j], .99).round(2))
            rng_ = pd.Series(Xf.max(0) - Xf.min(0), index=cols).sort_values(ascending=False)
            print("training range top features:\n", rng_.head(12).round(1).to_string())
            print("range drv_price_vs_category:", round(float(rng_["drv_price_vs_category"]), 2),
                  "| features with range > it:", int((rng_ > rng_["drv_price_vs_category"]).sum()), "of", len(cols))
df = pd.DataFrame(res)
from dq.config import RESULTS_DIR
df.to_csv(RESULTS_DIR / "review" / "h3_iforest_features.csv", index=False)
print(df.groupby(["regime","fs"])[["recall_ctx","flag_rate"]].agg(["mean","std"]).round(3))
