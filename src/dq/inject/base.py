"""Shared machinery for all injectors.

Principles (roadmap Phase 5):
- input is the clean table, output is a modified copy plus a separate label table;
- deterministic: same config and seed give identical output;
- non-overlapping: a row receives at most one anomaly (`InjectionContext.used`);
- duplicates are appended as new rows with fresh `_row_id`s; the copy is the anomaly.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

LABEL_COLUMNS = ["_row_id", "anomaly_type", "subtype", "column"]


@dataclass
class InjectionContext:
    df: pd.DataFrame                      # working copy, index = position 0..n-1
    rng: np.random.Generator
    reference: pd.DataFrame               # clean training data, for context-aware injectors
    used: set = field(default_factory=set)
    labels: list = field(default_factory=list)
    new_rows: list = field(default_factory=list)
    next_row_id: int = 0

    def __post_init__(self):
        self.next_row_id = int(self.df["_row_id"].max()) + 1

    # ---- row selection -------------------------------------------------------------
    def pool(self, mask: pd.Series | None = None) -> np.ndarray:
        idx = self.df.index.to_numpy() if mask is None else self.df.index[mask.to_numpy()].to_numpy()
        return idx[~np.isin(idx, np.fromiter(self.used, dtype=int))] if self.used else idx

    def take(self, n: int, mask: pd.Series | None = None, weights: np.ndarray | None = None) -> np.ndarray:
        """Pick n unused rows (optionally restricted by mask, optionally weighted) and mark them used."""
        if n <= 0:
            return np.array([], dtype=int)
        pool = self.pool(mask)
        if len(pool) < n:
            raise ValueError(f"requested {n} rows but only {len(pool)} eligible")
        p = None
        if weights is not None:
            w = pd.Series(weights, index=self.df.index).loc[pool].to_numpy(dtype=float)
            p = w / w.sum()
        chosen = np.sort(self.rng.choice(pool, size=n, replace=False, p=p))
        self.used.update(chosen.tolist())
        return chosen

    # ---- recording -----------------------------------------------------------------
    def label(self, idx, anomaly_type: str, subtype: str, column) -> None:
        row_ids = self.df.loc[idx, "_row_id"].to_numpy()
        cols = np.broadcast_to(np.asarray(column, dtype=object), row_ids.shape)
        self.labels.append(pd.DataFrame({"_row_id": row_ids, "anomaly_type": anomaly_type,
                                         "subtype": subtype, "column": cols}))

    def append_copies(self, copies: pd.DataFrame, anomaly_type: str, subtype: str, column=None) -> None:
        copies = copies.copy()
        copies["_row_id"] = np.arange(self.next_row_id, self.next_row_id + len(copies))
        self.next_row_id += len(copies)
        self.new_rows.append(copies)
        self.labels.append(pd.DataFrame({"_row_id": copies["_row_id"].to_numpy(), "anomaly_type": anomaly_type,
                                         "subtype": subtype, "column": column}))

    def result(self) -> "InjectionResult":
        df = pd.concat([self.df, *self.new_rows], ignore_index=True) if self.new_rows else self.df
        df = df.sort_values(["_batch_id", "_row_id"], kind="stable").reset_index(drop=True)
        labels = (pd.concat(self.labels, ignore_index=True) if self.labels
                  else pd.DataFrame(columns=LABEL_COLUMNS))
        return InjectionResult(df=df, labels=labels.sort_values("_row_id").reset_index(drop=True))


@dataclass
class InjectionResult:
    df: pd.DataFrame       # modified data (clean rows + anomalous rows), never has a label column
    labels: pd.DataFrame   # _row_id, anomaly_type, subtype, column


Injector = Callable[[InjectionContext, int, dict], None]


def split_counts(total: int, weights: dict[str, float]) -> dict[str, int]:
    """Split an integer total by weights using largest remainders (sums exactly to total)."""
    keys = list(weights)
    w = np.array([weights[k] for k in keys], dtype=float)
    raw = total * w / w.sum()
    base = np.floor(raw).astype(int)
    for i in np.argsort(-(raw - base))[: total - base.sum()]:
        base[i] += 1
    return dict(zip(keys, base.tolist()))


def random_hex_ids(rng: np.random.Generator, n: int, length: int = 32) -> np.ndarray:
    alphabet = np.array(list("0123456789abcdef"))
    return np.array(["".join(r) for r in rng.choice(alphabet, size=(n, length))])
