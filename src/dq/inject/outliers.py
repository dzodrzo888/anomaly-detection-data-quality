"""Statistical outliers (Section 2.2.4, Accuracy), following Chandola et al. (2009):

- point:      value extreme relative to the whole dataset (price x20-x100, freight x20-x50, weight x20-x50);
- contextual: value plausible globally but extreme within its category
              (a cheap-category item priced like a mid-range one, below every global outlier threshold);
- collective: a burst of consecutive orders from one seller state in one week with moderately inflated freight
              (each value alone is unremarkable; together they are anomalous, e.g. a broken freight calculator).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.inject.base import InjectionContext

TYPE = "outlier"


def point(ctx: InjectionContext, n: int, params: dict) -> None:
    ranges = params.get("ranges", {"price": [20, 100], "freight_value": [20, 50], "product_weight_g": [20, 50]})
    cols = np.array(list(ranges), dtype=object)
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        lo, hi = ranges[c]
        base = ctx.df.loc[rows, c].clip(lower=1.0)
        ctx.df.loc[rows, c] = (base * ctx.rng.uniform(lo, hi, size=len(rows))).round(2)
        ctx.label(rows, TYPE, "point", c)


def contextual(ctx: InjectionContext, n: int, params: dict) -> None:
    """Price set to k x category median, but kept under `global_cap` so global rules cannot see it."""
    lo, hi = params.get("factor_range", [5, 10])
    cap = params.get("global_cap", 260.0)
    stats = ctx.reference.groupby("product_category")["price"].agg(median="median", p99=lambda s: s.quantile(0.99))
    eligible = stats[(stats["p99"] * 1.2 < cap)]
    mask = ctx.df["product_category"].isin(eligible.index)
    idx = ctx.take(n, mask=mask)
    cat = ctx.df.loc[idx, "product_category"]
    med = cat.map(eligible["median"]).to_numpy()
    p99 = cat.map(eligible["p99"]).to_numpy()
    new = np.minimum(np.maximum(med * ctx.rng.uniform(lo, hi, size=len(idx)), p99 * 1.2), cap)
    ctx.df.loc[idx, "price"] = new.round(2)
    ctx.label(idx, TYPE, "contextual", "price")


def collective(ctx: InjectionContext, n: int, params: dict) -> None:
    """Bursts of `burst_size` consecutive orders (same week, same seller state) with freight x U(lo, hi)."""
    size = params.get("burst_size", 25)
    lo, hi = params.get("factor_range", [1.8, 2.6])
    n_bursts = max(1, round(n / size)) if n else 0
    groups = ctx.df.groupby(["_batch_id", "seller_state"]).groups
    candidates = [k for k, v in groups.items() if len(v) >= 3 * size]
    for g in ctx.rng.permutation(len(candidates)):
        if n_bursts == 0:
            break
        members = ctx.df.loc[groups[candidates[g]]].sort_values("purchase_ts").index.to_numpy()
        free = [i for i in members if i not in ctx.used]
        if len(free) < size:
            continue
        start = ctx.rng.integers(0, len(free) - size + 1)
        idx = np.array(free[start:start + size])
        ctx.used.update(idx.tolist())
        ctx.df.loc[idx, "freight_value"] = (ctx.df.loc[idx, "freight_value"] *
                                            ctx.rng.uniform(lo, hi, size=size)).round(2)
        ctx.label(idx, TYPE, "collective", "freight_value")
        n_bursts -= 1


SUBTYPES = {"point": point, "contextual": contextual, "collective": collective}
