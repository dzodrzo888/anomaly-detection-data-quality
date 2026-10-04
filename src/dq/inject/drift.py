"""Data drift (Section 2.2.5), Track B: applied per weekly batch, labeled per batch.

Scenarios (each applied from `start_batch` onwards):
- sudden:        a column is multiplied by `factor` in every drifted batch;
- gradual:       the factor ramps linearly from 1 to `factor` over `ramp_weeks`;
- category_mix:  a share of rows of the top-k categories is dropped, changing the category mix;
- missing_rate:  a column's null rate rises by `rate` (a legitimately nullable column, so
                 no single row is invalid; only the batch is).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class DriftResult:
    df: pd.DataFrame
    batch_labels: pd.DataFrame   # _batch_id, drifted (0/1), scenario, intensity (0..1 within ramp)


def _weeks_since(df: pd.DataFrame, start: str) -> pd.Series:
    return (pd.to_datetime(df["_batch_id"]) - pd.Timestamp(start)).dt.days // 7


def apply_drift(df: pd.DataFrame, scenario: dict, rng: np.random.Generator) -> DriftResult:
    df = df.copy()
    kind, start = scenario["type"], scenario["start_batch"]
    weeks = _weeks_since(df, start)
    drifted = weeks >= 0

    if kind in ("sudden", "gradual"):
        col, factor = scenario["column"], scenario["factor"]
        if kind == "sudden":
            mult = np.where(drifted, factor, 1.0)
        else:
            ramp = scenario.get("ramp_weeks", 12)
            progress = np.clip((weeks + 1) / ramp, 0, 1)
            mult = np.where(drifted, 1 + (factor - 1) * progress, 1.0)
        df[col] = (df[col] * mult).round(2)
        intensity = pd.Series(np.where(drifted, (mult - 1) / (factor - 1), 0.0), index=df.index)

    elif kind == "category_mix":
        col = scenario.get("column", "product_category")
        top = df.loc[~drifted, col].value_counts().index[: scenario.get("top_k", 3)]
        drop = drifted & df[col].isin(top) & (rng.random(len(df)) < scenario["drop_share"])
        df = df.loc[~drop].copy()
        drifted, intensity = drifted.loc[df.index], drifted.loc[df.index].astype(float)

    elif kind == "missing_rate":
        col = scenario["column"]
        hit = drifted & (rng.random(len(df)) < scenario["rate"])
        df.loc[hit, col] = None
        intensity = drifted.astype(float)

    else:
        raise ValueError(f"unknown drift type {kind}")

    labels = (pd.DataFrame({"_batch_id": df["_batch_id"], "drifted": drifted.astype(int), "intensity": intensity})
              .groupby("_batch_id").agg(drifted=("drifted", "max"), intensity=("intensity", "mean")).reset_index())
    labels["scenario"] = scenario.get("name", kind)
    return DriftResult(df=df.reset_index(drop=True), batch_labels=labels)
