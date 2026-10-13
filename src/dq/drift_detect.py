"""Track B: batch-level drift detection (Section 2.2.5, Decision D2).

Each weekly batch is summarised into a statistics vector. Three families of detectors decide whether a
batch has drifted relative to the reference period (clean 2017 weeks with enough volume):

- rules:  Great Expectations on the weekly metrics table, bounds = reference mean +- k std per metric
          (k calibrated so that 5 % of reference weeks raise an alarm);
- tests:  two-sample Kolmogorov-Smirnov on numeric columns (Bonferroni-corrected p-value AND effect size
          D > d_min, because with tens of thousands of reference rows any difference is "significant") and
          the Population Stability Index on categorical columns (incl. a NULL bucket), PSI > 0.2 = drift;
- ML:     Isolation Forest / LOF / autoencoder on standardised batch vectors, threshold = quantile of
          the reference scores.
Two reference strategies:
- fixed:   the reference is the 2017 period (stable, but goes stale as the business evolves);
- rolling: each batch is compared with the previous W batches. Rules and ML models then work on the
           batch's deviation from the trailing W-week mean ("delta vectors"); their normal variation is
           learned from 2017 deltas. Tests compare against the pooled rows of the previous W batches.
Volume (row count) is deliberately not a feature: Olist grows strongly over time, so it would
confound drift with business growth.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from dq.config import CAT_COLS, ID_COLS, NUM_COLS, TS_COLS, TS_FORMAT

MOMENT_COLS = ["price", "freight_value", "order_payment_value", "product_weight_g"]
SHARE_COLS = {"product_category": 10, "payment_type": 4, "customer_state": 5, "order_status": 2}
KS_COLS = MOMENT_COLS
PSI_COLS = ["product_category", "payment_type", "customer_state", "order_status"]
NULL_PSI_COLS = TS_COLS


class BatchProfiler:
    """Learns the category vocabularies from the reference data and computes weekly statistics."""

    def fit(self, ref: pd.DataFrame) -> "BatchProfiler":
        self.top_ = {c: ref[c].value_counts().index[:k].tolist() for c, k in SHARE_COLS.items()}
        return self

    def stats(self, df: pd.DataFrame) -> pd.DataFrame:
        rows = {}
        for b, g in df.groupby("_batch_id"):
            r = {}
            for c in MOMENT_COLS:
                x = np.log1p(pd.to_numeric(g[c], errors="coerce").clip(lower=0)).dropna()
                r[f"mean_log_{c}"], r[f"median_log_{c}"] = x.mean(), x.median()
                r[f"std_log_{c}"], r[f"p90_log_{c}"] = x.std(), x.quantile(0.9)
            for c in ID_COLS + TS_COLS + NUM_COLS + CAT_COLS:
                r[f"null_frac_{c}"] = g[c].isna().mean()
            for c, top in self.top_.items():
                share = g[c].value_counts(normalize=True)
                for v in top:
                    r[f"share_{c}={v}"] = share.get(v, 0.0)
                r[f"share_{c}=other"] = 1 - sum(share.get(v, 0.0) for v in top)
            p = pd.to_datetime(g["purchase_ts"], format=TS_FORMAT, errors="coerce")
            d = pd.to_datetime(g["delivered_customer_ts"], format=TS_FORMAT, errors="coerce")
            r["mean_delivery_days"] = (d - p).dt.total_seconds().div(86400).mean()
            rows[b] = r
        return pd.DataFrame.from_dict(rows, orient="index").rename_axis("_batch_id").sort_index()


# ---------------------------------------------------------------------------------------------------
class BatchRuleDetector:
    """GX expectations on the weekly metrics table (one row per batch): mean +- k * std per metric.

    k is calibrated on the reference weeks so that at most (1 - q) of them violate any rule, the same
    calibration the ML detectors get (threshold = q-quantile of reference scores). Without it, ~60
    metrics x 3-sigma bounds raise alarms almost every week (multiple comparisons).
    """

    def __init__(self, q: float = 0.95, sd_floor: float = 0.005):
        self.q, self.sd_floor = q, sd_floor

    def fit(self, ref_stats: pd.DataFrame) -> "BatchRuleDetector":
        self.mu_ = ref_stats.mean()
        self.sd_ = ref_stats.std().fillna(0).clip(lower=self.sd_floor)
        self.k_ = float(np.quantile(self._z(ref_stats).max(axis=1), self.q))
        self.bounds_ = {c: (self.mu_[c] - self.k_ * self.sd_[c], self.mu_[c] + self.k_ * self.sd_[c])
                        for c in ref_stats.columns}
        return self

    def _z(self, s: pd.DataFrame) -> pd.DataFrame:
        return ((s[self.mu_.index] - self.mu_) / self.sd_).abs().fillna(0)

    def predict(self, batch_stats: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.DataFrame]:
        from dq.rules.gx_suite import E, GXValidator, Rule
        df = batch_stats[list(self.bounds_)].reset_index(drop=True)
        safe = {c: f"m{i}" for i, c in enumerate(df.columns)}   # GX-friendly column names
        df = df.rename(columns=safe)
        df["_row_id"] = np.arange(len(df))
        rules = [Rule(c, "S", E.ExpectColumnValuesToBeBetween(column=safe[c], min_value=lo, max_value=hi))
                 for c, (lo, hi) in self.bounds_.items()]
        hits, _ = GXValidator().validate(df, rules)
        hits.index = batch_stats.index
        return hits.any(axis=1).astype(int), self._z(batch_stats).max(axis=1), hits


class StatTestDetector:
    """KS (numeric) + PSI (categorical and null-indicator) against the pooled reference rows."""

    def __init__(self, alpha: float = 0.01, psi_threshold: float = 0.2, d_min: float = 0.1):
        self.alpha, self.psi_threshold, self.d_min = alpha, psi_threshold, d_min

    def fit(self, ref: pd.DataFrame) -> "StatTestDetector":
        self.ref_num_ = {c: pd.to_numeric(ref[c], errors="coerce").dropna().to_numpy() for c in KS_COLS}
        self.ref_cat_ = {c: ref[c].fillna("<NULL>").value_counts(normalize=True) for c in PSI_COLS}
        self.ref_null_ = {c: ref[c].isna().mean() for c in NULL_PSI_COLS}
        return self

    @staticmethod
    def psi(expected: pd.Series, actual: pd.Series, eps: float = 1e-4) -> float:
        idx = expected.index.union(actual.index)
        e = expected.reindex(idx, fill_value=0).clip(lower=eps)
        a = actual.reindex(idx, fill_value=0).clip(lower=eps)
        return float(((a - e) * np.log(a / e)).sum())

    def predict(self, df: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
        """Returns (alarm, score, hits); score = max over tests of statistic / its threshold."""
        n_tests = len(KS_COLS)
        out, scores = {}, {}
        for b, g in df.groupby("_batch_id"):
            r, sc = {}, []
            for c in KS_COLS:
                x = pd.to_numeric(g[c], errors="coerce").dropna().to_numpy()
                ks = stats.ks_2samp(self.ref_num_[c], x)
                r[f"ks:{c}"] = (ks.pvalue < self.alpha / n_tests) and (ks.statistic > self.d_min)
                sc.append(ks.statistic / self.d_min)
            for c in PSI_COLS:
                v = self.psi(self.ref_cat_[c], g[c].fillna("<NULL>").value_counts(normalize=True))
                r[f"psi:{c}"] = v > self.psi_threshold
                sc.append(v / self.psi_threshold)
            for c in NULL_PSI_COLS:
                p0, p1 = self.ref_null_[c], g[c].isna().mean()
                v = self.psi(pd.Series([1 - p0, p0]), pd.Series([1 - p1, p1]))
                r[f"psi_null:{c}"] = v > self.psi_threshold
                sc.append(v / self.psi_threshold)
            out[b], scores[b] = r, max(sc)
        hits = pd.DataFrame.from_dict(out, orient="index").sort_index()
        return hits.any(axis=1).astype(int), pd.Series(scores).sort_index(), hits

    def predict_rolling(self, history: pd.DataFrame, data: pd.DataFrame, window: int) -> tuple[pd.Series, pd.DataFrame]:
        """Each batch of `data` is tested against the pooled rows of its previous `window` batches."""
        allrows = pd.concat([history, data], ignore_index=True)
        batches = sorted(allrows["_batch_id"].unique())
        alarms, scores, hits = {}, {}, []
        for b in sorted(data["_batch_id"].unique()):
            i = batches.index(b)
            prev = allrows[allrows["_batch_id"].isin(batches[max(0, i - window):i])]
            self.fit(prev)
            a, sc, h = self.predict(data[data["_batch_id"] == b])
            alarms[b], scores[b] = int(a.iloc[0]), float(sc.iloc[0])
            hits.append(h)
        return pd.Series(alarms).sort_index(), pd.Series(scores).sort_index(), pd.concat(hits)


def rolling_deltas(stats_frame: pd.DataFrame, window: int) -> pd.DataFrame:
    """Deviation of each batch's statistics from the mean of its previous `window` batches."""
    trailing = stats_frame.rolling(window, min_periods=window).mean().shift(1)
    return (stats_frame - trailing).iloc[window:]


class BatchMLDetector:
    """Any dq.models detector on standardised batch vectors."""

    def __init__(self, model, q: float = 0.95):
        self.model, self.q = model, q

    def fit(self, ref_stats: pd.DataFrame) -> "BatchMLDetector":
        self.cols_ = ref_stats.columns
        self.mu_, self.sd_ = ref_stats.mean(), ref_stats.std().replace(0, 1).fillna(1)
        X = self._x(ref_stats)
        self.model.fit(X)
        from dq.models import training_scores
        self.threshold_ = float(np.quantile(training_scores(self.model, X), self.q))
        return self

    def _x(self, s: pd.DataFrame) -> np.ndarray:
        X = ((s[self.cols_] - self.mu_) / self.sd_).fillna(0).to_numpy(dtype=np.float32)
        return np.clip(X, -50, 50)

    def predict(self, batch_stats: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
        score = pd.Series(self.model.score(self._x(batch_stats)), index=batch_stats.index)
        return (score > self.threshold_).astype(int), score
