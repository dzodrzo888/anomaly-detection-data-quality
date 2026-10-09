"""Phase 7: turn the landing table into a numeric matrix for the unsupervised detectors.

Feature groups (roadmap Phase 7):
- numeric:     log-transformed amounts, weights and dimensions (signed log keeps negatives visible);
- temporal:    durations between lifecycle timestamps (days);
- derived:     freight/price ratio, payment - (items + freight), price per kg, price vs category median;
- categorical: frequency encoding learned on the training data (unseen values -> 0);
- indicators:  is-null and fails-to-parse flags for every column;
- structural (optional, `structural=True`): key duplicate count, ID format, product->category mismatch.
  These encode what rules check; the ablation with/without them is part of the results.

Feature sets used in the experiments (`FEATURE_SETS`):
- structural: everything above;
- base:       without the structural group;
- raw:        generic encoding only, no domain knowledge: signed-log numbers, calendar parts of every
              timestamp that recur every week (weekday, hour), frequency-encoded categories and is-null flags (a value that
              fails to parse counts as null). Absolute time is left out on purpose: a first version encoded
              timestamps as days since a fixed origin, so every 2018 row lay outside the 2017 training range
              and LOF flagged 85 % of all rows; month
              was dropped for the same reason (unseen or rare months look novel). No durations, no derived ratios, no structural flags. This is the ablation that tests
              whether a detector finds anomalies nobody encoded for it (Section 3.3).

Scaling: continuous features are robust-scaled (median / IQR); binary indicators are standardised
with a variance floor, (x - p) / sqrt(max(p, 1e-3)(1 - p)), so a flag that never occurs in training
still gets a large value. Everything is clipped to +-50.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import CAT_COLS, ID_COLS, NUM_COLS, TS_COLS, TS_FORMAT

CONT_NUM = NUM_COLS
DURATIONS = {
    "approve_lag_h": ("purchase_ts", "approved_ts", 24.0),
    "carrier_days": ("purchase_ts", "delivered_carrier_ts", 1.0),
    "delivery_days": ("purchase_ts", "delivered_customer_ts", 1.0),
    "estimated_days": ("purchase_ts", "estimated_delivery_ts", 1.0),
    "late_days": ("estimated_delivery_ts", "delivered_customer_ts", 1.0),
}
ID_RE = r"^[0-9a-f]{32}$"
CLIP = 50.0
P_FLOOR = 1e-3


def _slog(x: pd.Series) -> pd.Series:
    return np.sign(x) * np.log1p(np.abs(x))


FEATURE_SETS = ("structural", "base", "raw")


class FeatureBuilder:
    def __init__(self, structural: bool = True, raw: bool = False):
        self.structural = structural and not raw
        self.raw = raw
        self.fitted = False

    @classmethod
    def from_set(cls, feature_set: str) -> "FeatureBuilder":
        if feature_set not in FEATURE_SETS:
            raise ValueError(f"unknown feature set {feature_set}")
        return cls(structural=feature_set == "structural", raw=feature_set == "raw")

    # ---- raw (unscaled) features -------------------------------------------------------------
    def _raw(self, df: pd.DataFrame) -> pd.DataFrame:
        if self.raw:
            return self._generic(df)
        f = {}
        num = {c: pd.to_numeric(df[c], errors="coerce") for c in CONT_NUM}
        for c, x in num.items():
            f[f"num_{c}"] = _slog(x)
        ts = {c: pd.to_datetime(df[c], format=TS_FORMAT, errors="coerce") for c in TS_COLS}
        for name, (a, b, unit) in DURATIONS.items():
            f[f"dur_{name}"] = (ts[b] - ts[a]).dt.total_seconds() / 86400.0 * unit
        price, freight = num["price"], num["freight_value"]
        f["drv_freight_ratio"] = freight / (price.abs() + 1.0)
        f["drv_payment_diff"] = _slog(num["order_payment_value"] - pd.to_numeric(df["order_items_value"]))
        f["drv_price_per_kg"] = _slog(price / (num["product_weight_g"].abs() / 1000.0 + 0.01))
        cat_med = df["product_category"].map(self.cat_price_median_) if self.fitted else np.nan
        f["drv_price_vs_category"] = _slog(price / pd.Series(cat_med, index=df.index).astype(float))
        f["time_purchase_hour"] = ts["purchase_ts"].dt.hour.astype(float)
        for c in CAT_COLS:
            f[f"freq_{c}"] = df[c].map(self.freq_[c]).astype(float).fillna(0.0) if self.fitted else np.nan

        bins = {}
        for c in ID_COLS + TS_COLS + CONT_NUM + CAT_COLS:
            bins[f"null_{c}"] = df[c].isna().astype(float)
        for c in TS_COLS:
            bins[f"badparse_{c}"] = (df[c].notna() & ts[c].isna()).astype(float)
        if self.structural:
            key_n = df.groupby(["order_id", "order_item_id"])["_row_id"].transform("size")
            bins["str_key_duplicate"] = (key_n > 1).astype(float)
            for c in ID_COLS:
                bins[f"str_badid_{c}"] = (~df[c].fillna("").str.match(ID_RE)).astype(float)
            mode_cat = df["product_id"].map(self.product_category_) if self.fitted else np.nan
            bins["str_category_mismatch"] = (pd.Series(mode_cat, index=df.index).notna()
                                             & (df["product_category"] != mode_cat)).astype(float)
        return pd.DataFrame(f, index=df.index), pd.DataFrame(bins, index=df.index)

    def _generic(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Feature set `raw`: what a generic encoder produces without knowing the domain."""
        f, bins = {}, {}
        for c in CONT_NUM:
            x = pd.to_numeric(df[c], errors="coerce")
            f[f"num_{c}"] = _slog(x)
            bins[f"null_{c}"] = x.isna().astype(float)
        for c in TS_COLS:
            t = pd.to_datetime(df[c], format=TS_FORMAT, errors="coerce")
            f[f"weekday_{c}"] = t.dt.weekday.astype(float)
            f[f"hour_{c}"] = t.dt.hour.astype(float)
            bins[f"null_{c}"] = t.isna().astype(float)
        for c in CAT_COLS:
            f[f"freq_{c}"] = df[c].map(self.freq_[c]).astype(float).fillna(0.0) if self.fitted else np.nan
            bins[f"null_{c}"] = df[c].isna().astype(float)
        for c in ID_COLS:
            bins[f"null_{c}"] = df[c].isna().astype(float)
        return pd.DataFrame(f, index=df.index), pd.DataFrame(bins, index=df.index)

    # ---- fit / transform -----------------------------------------------------------------------
    def fit(self, train: pd.DataFrame) -> "FeatureBuilder":
        self.freq_ = {c: train[c].value_counts(normalize=True) for c in CAT_COLS}
        price = pd.to_numeric(train["price"], errors="coerce")
        self.cat_price_median_ = price.groupby(train["product_category"]).median()
        self.product_category_ = train.groupby("product_id")["product_category"].agg(
            lambda s: s.mode().iloc[0] if s.notna().any() else np.nan)
        self.fitted = True
        cont, bins = self._raw(train)
        self.median_ = cont.median()
        q1, q3 = cont.quantile(0.25), cont.quantile(0.75)
        self.scale_ = (q3 - q1).replace(0, np.nan).fillna(cont.std()).replace(0, 1.0).fillna(1.0)
        self.p_ = bins.mean()
        self.columns_ = list(cont.columns) + list(bins.columns)
        return self

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        cont, bins = self._raw(df)
        cont = cont.fillna(self.median_)                     # imputation; the null flag carries the signal
        cont = (cont - self.median_) / self.scale_
        p = self.p_
        bins = (bins - p) / np.sqrt(np.maximum(p, P_FLOOR) * (1 - p))
        X = pd.concat([cont, bins], axis=1)[self.columns_].to_numpy(dtype=np.float32)
        return np.clip(np.nan_to_num(X, nan=0.0, posinf=CLIP, neginf=-CLIP), -CLIP, CLIP)

    def fit_transform(self, train: pd.DataFrame) -> np.ndarray:
        return self.fit(train).transform(train)
