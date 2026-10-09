"""Held-out anomaly types (review extension, Decision D11): errors the rule suite and the feature set were
NOT designed for. They test the claim of Section 3.3 that ML finds anomalies nobody anticipated.

The subtypes were picked from the causes in Section 2.3 (creation, transmission, integration) before any
result was seen, and are not tuned afterwards. Some are visible to the existing rules by accident (as real
unanticipated errors sometimes are); none has a rule or a feature written for it.

- unit_shift:          weight recorded in kg instead of g, or dimensions in m instead of cm (value / 1000 or / 100);
- swapped_values:      price and freight_value swapped by a column-mapping bug in an integration job;
- upstream_imputation: a missing freight or price silently replaced by the training mean upstream
                       (disguised missing value that looks perfectly ordinary);
- timezone_shift:      only purchase_ts converted from local time to UTC (+3 h) by one service;
- truncated_text:      product_category cut to 12 characters by a VARCHAR(12) column in a source service;
- stale_reference:     customer_state replaced by another valid state (stale customer master data).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.config import TS_FORMAT
from dq.inject.base import InjectionContext

TYPE = "novel"


def unit_shift(ctx: InjectionContext, n: int, params: dict) -> None:
    targets = {"product_weight_g": 1000.0, "product_length_cm": 100.0,
               "product_height_cm": 100.0, "product_width_cm": 100.0}
    cols = np.array(list(targets), dtype=object)
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx), p=[0.5, 1 / 6, 1 / 6, 1 / 6])
    for c in cols:
        rows = idx[col_choice == c]
        ctx.df.loc[rows, c] = (ctx.df.loc[rows, c] / targets[c]).round(3)
        ctx.label(rows, TYPE, "unit_shift", c)


def swapped_values(ctx: InjectionContext, n: int, params: dict) -> None:
    # only rows where the swap changes something noticeable (otherwise the label would be a no-op)
    differ = (ctx.df["price"] - ctx.df["freight_value"]).abs() > 1.0
    idx = ctx.take(n, mask=differ)
    price = ctx.df.loc[idx, "price"].to_numpy()
    ctx.df.loc[idx, "price"] = ctx.df.loc[idx, "freight_value"].to_numpy()
    ctx.df.loc[idx, "freight_value"] = price
    ctx.label(idx, TYPE, "swapped_values", "price,freight_value")


def upstream_imputation(ctx: InjectionContext, n: int, params: dict) -> None:
    cols = np.array(["freight_value", "price"], dtype=object)
    means = {c: round(float(ctx.reference[c].mean()), 2) for c in cols}
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        rows = rows[ctx.df.loc[rows, c].to_numpy() != means[c]]
        ctx.df.loc[rows, c] = means[c]
        ctx.label(rows, TYPE, "upstream_imputation", c)


def timezone_shift(ctx: InjectionContext, n: int, params: dict) -> None:
    hours = params.get("hours", 3)
    idx = ctx.take(n)
    ts = pd.to_datetime(ctx.df.loc[idx, "purchase_ts"], format=TS_FORMAT)
    ctx.df.loc[idx, "purchase_ts"] = (ts + pd.Timedelta(hours=hours)).dt.strftime(TS_FORMAT).to_numpy()
    ctx.label(idx, TYPE, "timezone_shift", "purchase_ts")


def truncated_text(ctx: InjectionContext, n: int, params: dict) -> None:
    width = params.get("width", 12)
    idx = ctx.take(n, mask=ctx.df["product_category"].str.len() > width)
    ctx.df.loc[idx, "product_category"] = ctx.df.loc[idx, "product_category"].str[:width].to_numpy()
    ctx.label(idx, TYPE, "truncated_text", "product_category")


def stale_reference(ctx: InjectionContext, n: int, params: dict) -> None:
    states = ctx.reference["customer_state"].dropna().unique()
    idx = ctx.take(n)
    current = ctx.df.loc[idx, "customer_state"].to_numpy()
    new = ctx.rng.choice(states, size=len(idx))
    while (clash := new == current).any():
        new[clash] = ctx.rng.choice(states, size=clash.sum())
    ctx.df.loc[idx, "customer_state"] = new
    ctx.label(idx, TYPE, "stale_reference", "customer_state")


SUBTYPES = {"unit_shift": unit_shift, "swapped_values": swapped_values,
            "upstream_imputation": upstream_imputation, "timezone_shift": timezone_shift,
            "truncated_text": truncated_text, "stale_reference": stale_reference}
