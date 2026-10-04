"""Derive the rule baseline's parameters from the CLEAN training data only (Decision D4).

Nothing here reads the injection config. The output is a plain dict that is saved next to
the results, so the thesis can list every threshold the baseline used.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import CAT_COLS, ID_COLS, NUM_COLS, TS_COLS

STAT_COLS = ["price", "freight_value", "order_payment_value", "product_weight_g"]


def learn_rule_profile(train_clean: pd.DataFrame, sources: dict[str, set] | None = None) -> dict:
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

    return {
        "required_columns": required,
        "nullable_columns": nullable,
        "allowed_values": {c: sorted(train_clean[c].dropna().unique().tolist()) for c in CAT_COLS},
        "installments_range": [int(train_clean["payment_installments"].min()),
                               int(train_clean["payment_installments"].max())],
        "payment_tolerance": 1.0,  # same tolerance as used to build the clean reference
        "stats": stats,
        "sources": sources or {},
    }


def statistical_bounds(profile: dict, method: str) -> dict[str, tuple[float | None, float | None]]:
    """Expected range per column (Section 3.1.2): z-score |z|>3, modified z-score >3.5, Tukey IQR 1.5."""
    out = {}
    for c, s in profile["stats"].items():
        if method == "zscore":
            lo, hi = s["mean"] - 3 * s["std"], s["mean"] + 3 * s["std"]
        elif method == "modz":
            half = 3.5 * s["mad"] / 0.6745
            lo, hi = s["median"] - half, s["median"] + half
        elif method == "iqr":
            lo, hi = s["q1"] - 1.5 * s["iqr"], s["q3"] + 1.5 * s["iqr"]
        else:
            raise ValueError(method)
        out[c] = (None if lo <= 0 else lo, hi)   # negative lower bounds are meaningless for these columns
    return out
