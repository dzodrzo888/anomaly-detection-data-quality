"""Derive the rule baseline's parameters from the CLEAN training data only (Decision D4).

Nothing here reads the injection config. The output is a plain dict that is saved next to
the results, so the thesis can list every threshold the baseline used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import CAT_COLS, ID_COLS, NUM_COLS, TS_COLS

STAT_COLS = ["price", "freight_value", "order_payment_value", "product_weight_g"]
MIN_GROUP = 30          # smallest category that gets its own contextual bound; smaller ones use the global one
# Defaults of the review-extension rules; scripts/tune_rules.py selects them on the seed-0 injection
# (the same protocol as the ML hyperparameters) and writes configs/tuned_rules.yaml.
EXTRA_DEFAULTS = {"ctx_method": "modz", "ctx_param": 3.5, "burst_window": 15, "burst_quantile": 0.995}


def contextual_bounds(lp: pd.Series, method: str, param: float) -> tuple[float, float]:
    """Bounds on log1p(price) within one category: robust z (modz, param = k) or quantiles (param = q)."""
    if method == "modz":
        r = _robust(lp)
        half = param * max(r["mad"], 1e-6) / 0.6745
        return r["median"] - half, r["median"] + half
    if method == "quantile":
        return float(lp.quantile(1 - param)), float(lp.quantile(param))
    raise ValueError(method)


def _robust(x: pd.Series) -> dict:
    med = float(x.median())
    return {"median": med, "mad": float(np.median(np.abs(x - med)))}


def freight_residual(df: pd.DataFrame, expected: dict) -> pd.Series:
    """log1p(freight) minus the clean-training median for the same (seller_state, customer_state) route."""
    lf = np.log1p(pd.to_numeric(df["freight_value"], errors="coerce").clip(lower=0))
    route = df["seller_state"].astype(str) + ">" + df["customer_state"].astype(str)
    exp = route.map(expected["route"]).fillna(df["seller_state"].map(expected["seller_state"])).fillna(expected["global"])
    return lf - exp


def windowed_residual(df: pd.DataFrame, residual: pd.Series, window: int) -> pd.Series:
    """Centred rolling median of the freight residual over consecutive orders of one seller state per batch.

    A single expensive shipment barely moves a rolling median; a burst of moderately inflated ones does.
    This is a collective-anomaly check written as an ordinary window function (it ports to SQL).
    """
    order = pd.to_datetime(df["purchase_ts"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    tmp = pd.DataFrame({"b": df["_batch_id"], "s": df["seller_state"], "t": order, "r": residual}, index=df.index)
    tmp = tmp.sort_values(["b", "s", "t"], kind="stable")
    out = tmp.groupby(["b", "s"], sort=False)["r"].transform(
        lambda x: x.rolling(window, center=True, min_periods=window).median())
    return out.reindex(df.index)


def load_lag_hours(df: pd.DataFrame) -> pd.Series:
    """Hours between the purchase and the load of the batch that delivered the row (NaN if unparseable)."""
    loaded = pd.to_datetime(df["_source_loaded_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    bought = pd.to_datetime(df["purchase_ts"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    return (loaded - bought).dt.total_seconds() / 3600


def learn_rule_profile(train_clean: pd.DataFrame, sources: dict[str, set] | None = None,
                       extra: dict | None = None) -> dict:
    extra = {**EXTRA_DEFAULTS, **(extra or {})}
    cols = ID_COLS + ["order_item_id"] + TS_COLS + NUM_COLS + CAT_COLS
    required = [c for c in cols if train_clean[c].notna().all()]
    nullable = [c for c in cols if c not in required]

    stats = {}
    for c in STAT_COLS:
        x = train_clean[c].astype(float)
        q1, med, q3 = x.quantile([0.25, 0.5, 0.75])
        mad = float(np.median(np.abs(x - med)))
        stats[c] = {
            "mean": float(x.mean()), "std": float(x.std()),
            "median": float(med), "mad": mad,
            "q1": float(q1), "q3": float(q3), "iqr": float(q3 - q1),
        }

    # contextual bound: robust z of log price within the product category (Section 2.2.4, contextual)
    lp = np.log1p(train_clean["price"].astype(float).clip(lower=0))
    m, prm = extra["ctx_method"], extra["ctx_param"]
    by_cat = {c: contextual_bounds(g, m, prm) for c, g in lp.groupby(train_clean["product_category"])
              if len(g) >= MIN_GROUP}
    log_stats = {}
    for c in STAT_COLS:
        x = np.log1p(train_clean[c].astype(float).clip(lower=0))
        q1, q3 = x.quantile([0.25, 0.75])
        log_stats[c] = {"mean": float(x.mean()), "std": float(x.std()), **_robust(x),
                        "q1": float(q1), "q3": float(q3), "iqr": float(q3 - q1)}

    # collective bound: expected freight per route, then the windowed residual on clean training data
    lf = np.log1p(train_clean["freight_value"].astype(float).clip(lower=0))
    route = train_clean["seller_state"] + ">" + train_clean["customer_state"]
    route_n = route.value_counts()
    expected = {"route": lf.groupby(route).median()[route_n[route_n >= MIN_GROUP].index].to_dict(),
                "seller_state": lf.groupby(train_clean["seller_state"]).median().to_dict(),
                "global": float(lf.median())}
    w = windowed_residual(train_clean, freight_residual(train_clean, expected), extra["burst_window"]).dropna()
    lag = load_lag_hours(train_clean).dropna()

    return {
        "extra_params": extra,
        "contextual": {"price_by_category": by_cat, "price_global": contextual_bounds(lp, m, prm)},
        "log_stats": log_stats,
        "burst": {"expected_freight": expected, "window": extra["burst_window"],
                  "threshold": float(w.quantile(extra["burst_quantile"]))},
        # timeliness: hours from purchase to load, rounded outward to whole hours (an SLA is stated in hours)
        "freshness": {"min_lag_hours": float(np.floor(lag.min())), "max_lag_hours": float(np.ceil(lag.max()))},
        "required_columns": required,
        "nullable_columns": nullable,
        "allowed_values": {c: sorted(train_clean[c].dropna().unique().tolist()) for c in CAT_COLS},
        "installments_range": [int(train_clean["payment_installments"].min()),
                               int(train_clean["payment_installments"].max())],
        "payment_tolerance": 1.0,  # same tolerance as used to build the clean reference
        "stats": stats,
        "sources": sources or {},
    }


LOG_METHODS = {"logz": "zscore", "logmodz": "modz", "logiqr": "iqr"}


def statistical_bounds(profile: dict, method: str) -> dict[str, tuple[float | None, float | None]]:
    """Expected range per column (Section 3.1.2): z-score |z|>3, modified z-score >3.5, Tukey IQR 1.5.

    The `log*` methods apply the same rule to log1p(x), the usual fix for right-skewed amounts, and map
    the bounds back to the original scale (log1p is monotone, so this is exactly the same check).
    """
    if method in LOG_METHODS:
        out = {}
        for c, s in profile["log_stats"].items():
            lo, hi = _bounds(s, LOG_METHODS[method])
            out[c] = (None if np.expm1(lo) <= 0 else float(np.expm1(lo)), float(np.expm1(hi)))
        return out
    out = {}
    for c, s in profile["stats"].items():
        lo, hi = _bounds(s, method)
        out[c] = (None if lo <= 0 else lo, hi)   # negative lower bounds are meaningless for these columns
    return out


def _bounds(s: dict, method: str) -> tuple[float, float]:
    if method == "zscore":
        return s["mean"] - 3 * s["std"], s["mean"] + 3 * s["std"]
    if method == "modz":
        half = 3.5 * s["mad"] / 0.6745
        return s["median"] - half, s["median"] + half
    if method == "iqr":
        return s["q1"] - 1.5 * s["iqr"], s["q3"] + 1.5 * s["iqr"]
    raise ValueError(method)
