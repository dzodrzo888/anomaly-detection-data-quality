"""Shared helpers for the Track A experiment scripts: data splits, model runs, thresholds."""
from __future__ import annotations

import time
import tracemalloc
from dataclasses import dataclass

import numpy as np
import pandas as pd

from dq.config import INTERIM_DIR, TRAIN_END, load_yaml
from dq.features import FeatureBuilder
from dq.inject import inject
from dq.models import make_model, training_scores


@dataclass
class Split:
    train_clean: pd.DataFrame
    train_dirty: pd.DataFrame
    test: pd.DataFrame
    labels: pd.DataFrame
    y_test: np.ndarray


def get_dataset(clean: pd.DataFrame, rate: float, seed: int, injection_config: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the injected dataset from cache, or create it."""
    stem = injection_config.rsplit("/", 1)[-1].removesuffix(".yaml")
    # the base config keeps the original cache names; any other config gets its own files
    tag = f"r{rate:g}_s{seed}" + ("" if stem == "injection_base" else f"_{stem}")
    dp, lp = INTERIM_DIR / f"dirty_{tag}.parquet", INTERIM_DIR / f"labels_{tag}.parquet"
    if dp.exists() and lp.exists():
        return pd.read_parquet(dp), pd.read_parquet(lp)
    cfg = load_yaml(injection_config)
    cfg["total_rate"] = rate
    res = inject(clean, cfg, seed)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    res.df.to_parquet(dp, index=False)
    res.labels.to_parquet(lp, index=False)
    return res.df, res.labels


def make_split(clean: pd.DataFrame, dirty: pd.DataFrame, labels: pd.DataFrame) -> Split:
    # split on _batch_id, never on purchase_ts (which may be malformed in the dirty data)
    test = dirty[dirty["_batch_id"] >= TRAIN_END].reset_index(drop=True)
    return Split(
        train_clean=clean[clean["_batch_id"] < TRAIN_END].reset_index(drop=True),
        train_dirty=dirty[dirty["_batch_id"] < TRAIN_END].reset_index(drop=True),
        test=test,
        labels=labels,
        y_test=test["_row_id"].isin(labels["_row_id"]).to_numpy().astype(int),
    )


def run_model(name: str, params: dict, split: Split, regime: str, structural: bool | str, seed: int,
              q: float) -> dict:
    """Fit features + model under a training regime; return scores, predictions and cost.

    `structural` is either a bool (True = "structural", False = "base") or a feature-set name.
    """
    fset = structural if isinstance(structural, str) else ("structural" if structural else "base")
    tracemalloc.start()
    t0 = time.perf_counter()
    fit_df = {"clean": split.train_clean, "contaminated": split.train_dirty, "transductive": split.test}[regime]
    fb = FeatureBuilder.from_set(fset).fit(fit_df)
    X_fit, X_test = fb.transform(fit_df), fb.transform(split.test)
    model = make_model(name, seed, **params)
    if regime == "transductive" and name == "lof":
        # classical in-sample LOF (novelty=False semantics)
        from sklearn.neighbors import LocalOutlierFactor
        lof = LocalOutlierFactor(n_neighbors=params.get("n_neighbors", 20), n_jobs=-1).fit(X_test)
        score = -lof.negative_outlier_factor_
        fit_scores = score
    else:
        model.fit(X_fit)
        score = model.score(X_test)
        fit_scores = score if regime == "transductive" else training_scores(model, X_fit)
    threshold = float(np.quantile(fit_scores, q))
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"score": score, "pred": (score > threshold).astype(int), "threshold": threshold,
            "seconds": elapsed, "peak_mb": peak / 2**20, "n_features": X_test.shape[1]}
