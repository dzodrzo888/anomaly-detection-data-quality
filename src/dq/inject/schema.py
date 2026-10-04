"""Schema and integrity-constraint violations (Section 2.2.3, Validity and Consistency).

Intra-relational, single attribute:  negative_price, invalid_status, malformed_id, malformed_timestamp
Intra-relational, multi attribute:   delivered_before_purchase, payment_mismatch
Inter-relational (inclusion dep.):   orphan_fk
Functional dependency:               fd_violation  (product_id -> product_category)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import TS_FORMAT
from dq.inject.base import InjectionContext, random_hex_ids

TYPE = "schema"


def negative_price(ctx: InjectionContext, n: int, params: dict) -> None:
    idx = ctx.take(n)
    zero = ctx.rng.random(len(idx)) < params.get("zero_share", 0.2)
    ctx.df.loc[idx, "price"] = np.where(zero, 0.0, -ctx.df.loc[idx, "price"].to_numpy())
    ctx.label(idx, TYPE, "negative_price", "price")


def invalid_status(ctx: InjectionContext, n: int, params: dict) -> None:
    values = params.get("values", ["DELIVERED", "deliverd", "unknown", "pending_review", "Canceled"])
    idx = ctx.take(n)
    ctx.df.loc[idx, "order_status"] = ctx.rng.choice(values, size=len(idx))
    ctx.label(idx, TYPE, "invalid_status", "order_status")


def _corrupt_id(rng: np.random.Generator, value: str) -> str:
    kind = rng.integers(0, 4)
    if kind == 0:
        return value[: rng.integers(8, 31)]          # truncated
    if kind == 1:
        return value.upper()                         # wrong case
    if kind == 2:
        return f"ID-{value}"                         # foreign prefix
    return value[:16] + "-" + value[16:]             # injected separator


def malformed_id(ctx: InjectionContext, n: int, params: dict) -> None:
    cols = params.get("columns", ["customer_id", "product_id", "seller_id", "order_id"])
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        ctx.df.loc[rows, c] = [_corrupt_id(ctx.rng, v) for v in ctx.df.loc[rows, c]]
        ctx.label(rows, TYPE, "malformed_id", c)


def malformed_timestamp(ctx: InjectionContext, n: int, params: dict) -> None:
    """Wrong format or wrong type in a text timestamp column (e.g. US date, epoch, free text)."""
    col = params.get("column", "purchase_ts")
    idx = ctx.take(n)
    ts = pd.to_datetime(ctx.df.loc[idx, col], format=TS_FORMAT)
    kinds = ctx.rng.integers(0, 4, size=len(idx))
    out = np.where(kinds == 0, ts.dt.strftime("%m/%d/%Y %H:%M").to_numpy(),
          np.where(kinds == 1, (ts.astype("int64") // 10**9).astype(str).to_numpy(),
          np.where(kinds == 2, ts.dt.strftime("%Y-%m-%dT%H:%M:%S.000Z").to_numpy(),
                   "not_a_timestamp")))
    ctx.df.loc[idx, col] = out
    ctx.label(idx, TYPE, "malformed_timestamp", col)


def orphan_fk(ctx: InjectionContext, n: int, params: dict) -> None:
    """Well-formed ids that do not exist in the owning source service (inclusion dependency)."""
    cols = params.get("columns", ["customer_id", "product_id", "seller_id"])
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        new = random_hex_ids(ctx.rng, len(rows))
        assert not np.isin(new, ctx.reference[c].to_numpy()).any()
        ctx.df.loc[rows, c] = new
        ctx.label(rows, TYPE, "orphan_fk", c)


def fd_violation(ctx: InjectionContext, n: int, params: dict) -> None:
    """Same product_id, different category than the catalog says."""
    idx = ctx.take(n)
    cats = ctx.reference["product_category"].unique()
    current = ctx.df.loc[idx, "product_category"].to_numpy()
    new = ctx.rng.choice(cats, size=len(idx))
    while (clash := new == current).any():
        new[clash] = ctx.rng.choice(cats, size=clash.sum())
    ctx.df.loc[idx, "product_category"] = new
    ctx.label(idx, TYPE, "fd_violation", "product_category")


def delivered_before_purchase(ctx: InjectionContext, n: int, params: dict) -> None:
    idx = ctx.take(n, mask=ctx.df["delivered_customer_ts"].notna())
    purchase = pd.to_datetime(ctx.df.loc[idx, "purchase_ts"], format=TS_FORMAT)
    days = ctx.rng.integers(1, params.get("max_days", 30), size=len(idx))
    ctx.df.loc[idx, "delivered_customer_ts"] = (purchase - pd.to_timedelta(days, unit="D")).dt.strftime(TS_FORMAT).to_numpy()
    ctx.label(idx, TYPE, "delivered_before_purchase", "delivered_customer_ts")


def payment_mismatch(ctx: InjectionContext, n: int, params: dict) -> None:
    """Payment total no longer equals items + freight of the order."""
    lo, hi = params.get("factor_range", [1.3, 2.5])
    idx = ctx.take(n)
    factor = ctx.rng.uniform(lo, hi, size=len(idx))
    factor = np.where(ctx.rng.random(len(idx)) < 0.5, factor, 1 / factor)
    ctx.df.loc[idx, "order_payment_value"] = (ctx.df.loc[idx, "order_payment_value"] * factor).round(2)
    ctx.label(idx, TYPE, "payment_mismatch", "order_payment_value")


SUBTYPES = {
    "negative_price": negative_price, "invalid_status": invalid_status, "malformed_id": malformed_id,
    "malformed_timestamp": malformed_timestamp, "orphan_fk": orphan_fk, "fd_violation": fd_violation,
    "delivered_before_purchase": delivered_before_purchase, "payment_mismatch": payment_mismatch,
}
