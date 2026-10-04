"""Duplicate records (Section 2.2.2, Uniqueness).

The original row is reserved (marked used, left clean); a copy with a new `_row_id` is appended
and labeled. Subtypes mirror the causes in Section 2.3:
- exact:   the same record loaded twice in the same batch;
- near:    same key, small jitter in timestamp / amount (re-serialisation by another service);
- retry:   the same record re-sent in a later batch by a retry mechanism;
- rekeyed: a retry that created a new line item (key differs, content identical).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import TS_FORMAT
from dq.inject.base import InjectionContext

TYPE = "duplicate"


def _originals(ctx: InjectionContext, n: int) -> pd.DataFrame:
    return ctx.df.loc[ctx.take(n)].copy()


def exact(ctx: InjectionContext, n: int, params: dict) -> None:
    ctx.append_copies(_originals(ctx, n), TYPE, "exact")


def near(ctx: InjectionContext, n: int, params: dict) -> None:
    copies = _originals(ctx, n)
    ts = pd.to_datetime(copies["purchase_ts"], format=TS_FORMAT)
    jitter = ctx.rng.integers(1, params.get("max_jitter_seconds", 120), size=len(copies))
    sign = ctx.rng.choice([-1, 1], size=len(copies))
    copies["purchase_ts"] = (ts + pd.to_timedelta(sign * jitter, unit="s")).dt.strftime(TS_FORMAT).to_numpy()
    cents = ctx.rng.choice([-0.01, 0.01], size=len(copies))
    copies["freight_value"] = (copies["freight_value"] + cents).clip(lower=0).round(2)
    ctx.append_copies(copies, TYPE, "near", "purchase_ts,freight_value")


def retry(ctx: InjectionContext, n: int, params: dict) -> None:
    copies = _originals(ctx, n)
    delay_weeks = ctx.rng.integers(1, params.get("max_delay_weeks", 3) + 1, size=len(copies))
    batch = pd.to_datetime(copies["_batch_id"]) + pd.to_timedelta(7 * delay_weeks, unit="D")
    copies["_batch_id"] = batch.dt.strftime("%Y-%m-%d").to_numpy()
    loaded = pd.to_datetime(copies["_source_loaded_at"]) + pd.to_timedelta(7 * delay_weeks, unit="D")
    copies["_source_loaded_at"] = loaded.dt.strftime(TS_FORMAT).to_numpy()
    ctx.append_copies(copies, TYPE, "retry", "_batch_id")


def rekeyed(ctx: InjectionContext, n: int, params: dict) -> None:
    copies = _originals(ctx, n)
    max_item = ctx.df.groupby("order_id")["order_item_id"].max()
    copies["order_item_id"] = (copies["order_id"].map(max_item) + 1).astype(ctx.df["order_item_id"].dtype).to_numpy()
    ctx.append_copies(copies, TYPE, "rekeyed", "order_item_id")


SUBTYPES = {"exact": exact, "near": near, "retry": retry, "rekeyed": rekeyed}
