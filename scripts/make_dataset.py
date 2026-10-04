"""Produce a dirty central table and its label table from the frozen clean reference.

    python scripts/make_dataset.py --rate 0.05 --seed 1 [--to-duckdb]

Writes data/interim/dirty_r{rate}_s{seed}.parquet and labels_r{rate}_s{seed}.parquet, and with
--to-duckdb also warehouse.fact_order_items_dirty / warehouse.labels.
"""
from __future__ import annotations

import argparse

import pandas as pd

from dq.config import INTERIM_DIR, TABLES_DIR, load_yaml
from dq.etl import load_clean
from dq.inject import inject


def dataset_paths(rate: float, seed: int):
    tag = f"r{rate:g}_s{seed}"
    return INTERIM_DIR / f"dirty_{tag}.parquet", INTERIM_DIR / f"labels_{tag}.parquet"


def make(rate: float, seed: int, config: str = "injection_base.yaml", clean: pd.DataFrame | None = None):
    cfg = load_yaml(config)
    cfg["total_rate"] = rate
    clean = load_clean() if clean is None else clean
    res = inject(clean, cfg, seed)
    data_path, label_path = dataset_paths(rate, seed)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    res.df.to_parquet(data_path, index=False)
    res.labels.to_parquet(label_path, index=False)
    return res


def summary(labels: pd.DataFrame, n_rows: int) -> pd.DataFrame:
    s = labels.groupby(["anomaly_type", "subtype"]).size().rename("rows").reset_index()
    s["pct_of_table"] = (100 * s["rows"] / n_rows).round(3)
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rate", type=float, default=0.05)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--config", default="injection_base.yaml")
    p.add_argument("--to-duckdb", action="store_true")
    a = p.parse_args()
    res = make(a.rate, a.seed, a.config)
    s = summary(res.labels, len(res.df))
    print(s.to_string(index=False))
    print(f"\nrows: {len(res.df):,}  anomalous: {len(res.labels):,} ({100 * len(res.labels) / len(res.df):.2f} %)")
    s.to_markdown(TABLES_DIR / f"injection_summary_r{a.rate:g}.md", index=False)
    if a.to_duckdb:
        from dq.ingest import connect
        con = connect()
        con.register("dirty", res.df)
        con.register("labels_df", res.labels)
        con.execute("CREATE OR REPLACE TABLE warehouse.fact_order_items_dirty AS SELECT * FROM dirty")
        con.execute("CREATE OR REPLACE TABLE warehouse.labels AS SELECT * FROM labels_df")
        con.close()
