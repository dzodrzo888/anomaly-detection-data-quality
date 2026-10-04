"""Missing values (Section 2.2.1, Completeness): MCAR, MAR, MNAR and placeholder values."""
from __future__ import annotations

import numpy as np
import pandas as pd

from dq.inject.base import InjectionContext

TYPE = "missing"

# Columns that are required in the clean data (never legitimately NULL).
DEFAULT_MCAR_COLS = ["price", "freight_value", "product_weight_g", "payment_type",
                     "product_category", "customer_state", "approved_ts", "customer_id"]


def _set_missing(ctx: InjectionContext, idx, column: str) -> None:
    ctx.df.loc[idx, column] = np.nan if pd.api.types.is_numeric_dtype(ctx.df[column]) else None


def mcar(ctx: InjectionContext, n: int, params: dict) -> None:
    """Missing Completely At Random: uniformly chosen rows, uniformly chosen required column."""
    cols = params.get("columns", DEFAULT_MCAR_COLS)
    idx = ctx.take(n)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        _set_missing(ctx, rows, c)
        ctx.label(rows, TYPE, "mcar", c)


def mar(ctx: InjectionContext, n: int, params: dict) -> None:
    """Missing At Random: weight goes missing far more often for a few categories (depends on an observed column)."""
    col = params.get("column", "product_weight_g")
    by = params.get("depends_on", "product_category")
    n_groups = params.get("n_groups", 3)
    boost = params.get("boost", 20.0)
    groups = ctx.df[by].value_counts().index[:15]
    hot = ctx.rng.choice(groups, size=n_groups, replace=False)
    weights = np.where(ctx.df[by].isin(hot), boost, 1.0)
    idx = ctx.take(n, weights=weights)
    _set_missing(ctx, idx, col)
    ctx.label(idx, TYPE, "mar", col)


def mnar(ctx: InjectionContext, n: int, params: dict) -> None:
    """Missing Not At Random: the probability of a missing price grows with the price itself."""
    col = params.get("column", "price")
    power = params.get("power", 2.0)
    weights = ctx.df[col].rank(pct=True).to_numpy() ** power
    idx = ctx.take(n, weights=weights)
    _set_missing(ctx, idx, col)
    ctx.label(idx, TYPE, "mnar", col)


def placeholder(ctx: InjectionContext, n: int, params: dict) -> None:
    """Disguised missing values: -1 / 0 in numeric columns, 'N/A' / '' in text columns."""
    num_cols = params.get("numeric_columns", ["price", "freight_value", "product_weight_g"])
    txt_cols = params.get("text_columns", ["payment_type", "customer_state", "product_category"])
    idx = ctx.take(n)
    cols = np.array(num_cols + txt_cols, dtype=object)
    col_choice = ctx.rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        if not len(rows):
            continue
        values = np.array([-1.0, 0.0] if c in num_cols else ["N/A", ""], dtype=object)
        pick = ctx.rng.integers(0, 2, size=len(rows))
        # never write a placeholder equal to the current value (would be a silent no-op)
        pick = np.where(ctx.df.loc[rows, c].to_numpy() == values[pick], 1 - pick, pick)
        new = values[pick]
        ctx.df.loc[rows, c] = new.astype(float) if c in num_cols else new
        ctx.label(rows, TYPE, "placeholder", c)


SUBTYPES = {"mcar": mcar, "mar": mar, "mnar": mnar, "placeholder": placeholder}
