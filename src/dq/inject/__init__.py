"""Anomaly injection framework (Phase 5).

    result = inject(clean_df, cfg, seed)        # Track A, record-level labels
    drift  = apply_drift(df, scenario, rng)     # Track B, batch-level labels
"""
from __future__ import annotations

import pandas as pd

from dq.config import TRAIN_END, rng as make_rng
from dq.inject import duplicates, missing, novel, outliers, schema
from dq.inject.base import InjectionContext, InjectionResult, split_counts
from dq.inject.drift import DriftResult, apply_drift

REGISTRY = {
    missing.TYPE: missing.SUBTYPES,
    duplicates.TYPE: duplicates.SUBTYPES,
    schema.TYPE: schema.SUBTYPES,
    outliers.TYPE: outliers.SUBTYPES,
    novel.TYPE: novel.SUBTYPES,
}

# Collective outliers claim contiguous blocks, so they run before the uniform injectors.
ORDER = [(outliers.TYPE, "collective"), (duplicates.TYPE, None), (schema.TYPE, None),
         (outliers.TYPE, None), (missing.TYPE, None), (novel.TYPE, None)]


def plan_counts(n_rows: int, cfg: dict) -> dict[tuple[str, str], int]:
    """How many rows each (type, subtype) injector gets for this config."""
    total = round(n_rows * cfg["total_rate"])
    per_type = split_counts(total, cfg["mix"])
    plan = {}
    for t, n_t in per_type.items():
        weights = cfg.get("subtypes", {}).get(t) or {s: 1.0 for s in REGISTRY[t]}
        for s, n_s in split_counts(n_t, weights).items():
            plan[(t, s)] = n_s
    return plan


def inject(df: pd.DataFrame, cfg: dict, seed: int, reference: pd.DataFrame | None = None) -> InjectionResult:
    """Inject labeled anomalies into a copy of the clean table. Deterministic in (cfg, seed)."""
    df = df.reset_index(drop=True).copy()
    if reference is None:
        reference = df[df["purchase_ts"] < TRAIN_END]
    ctx = InjectionContext(df=df, rng=make_rng(seed), reference=reference)
    plan = plan_counts(len(df), cfg)
    params = cfg.get("params", {})
    done = set()
    for t, only in ORDER:
        for (pt, s), n in plan.items():
            if pt != t or (only and s != only) or (pt, s) in done:
                continue
            REGISTRY[t][s](ctx, n, params.get(s, {}))
            done.add((pt, s))
    return ctx.result()


__all__ = ["inject", "plan_counts", "apply_drift", "DriftResult", "InjectionResult", "REGISTRY"]
