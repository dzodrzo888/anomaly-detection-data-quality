"""Review extension (D16): how the checks scale with data volume on one machine.

    python scripts/scale_test.py [--factors 1 10 50 100] [--gx-factors 1 5] [--ml-sizes 50000 200000 500000]

1. Rules as warehouse SQL (DuckDB): the 2018 test set of the 5 % / seed-1 dataset is replicated k times.
   Valid ids get a fresh md5 per copy and malformed ones a suffix, so key, regex and FK rules behave exactly
   as in the original; the flagged count must therefore be exactly k x the 1x count (checked).
2. The same rules in Great Expectations (pandas) at small factors, for the push-down argument (Section 4.4).
3. ML detectors: fit time vs training size (jittered resamples of the clean 2017 feature matrix) and
   scoring time for the largest replicated test set. ML cannot be pushed into the warehouse as SQL;
   these numbers show what extracting the data costs instead.

Writes results/review/scale_rules.csv, scale_ml.csv and scale_run_info.json. Timings are observations on
one laptop (see run_info), not a benchmark.
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from dq.config import RESULTS_DIR, TRAIN_END, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.experiment import get_dataset
from dq.features import FeatureBuilder
from dq.ingest import connect
from dq.models import make_model
from dq.rules import RuleBaseline
from dq.rules.sql_rules import build_rule_sql

OUT = RESULTS_DIR / "review"
ID_RE = "^[0-9a-f]{32}$"


def replicate_sql(k: int) -> str:
    return f"""
CREATE OR REPLACE TEMP TABLE fact_scaled AS
SELECT * REPLACE (
    _row_id + r * 10000000 AS _row_id,
    CASE WHEN r = 0 THEN order_id
         WHEN regexp_full_match(order_id, '{ID_RE}') THEN md5(order_id || '#' || r::VARCHAR)
         ELSE order_id || '#' || r::VARCHAR END AS order_id)
FROM fact_base, range({k}) t(r)
"""


def rules_sql(con, profile: dict, factors: list[int]) -> list[dict]:
    sql = build_rule_sql(profile, "duckdb", {"fact": "fact_scaled", "customers": "src_customers.customers",
                                             "products": "src_catalog.products", "sellers": "src_catalog.sellers",
                                             "catalog_categories": "catalog_categories"})
    rows, base = [], None
    for k in factors:
        con.execute(replicate_sql(k))
        n = con.sql("SELECT count(*) FROM fact_scaled").fetchone()[0]
        times = []
        for _ in range(3):
            t0 = time.perf_counter()
            flagged = con.sql(f"SELECT count(*) FILTER (WHERE any_violation) FROM ({sql})").fetchone()[0]
            times.append(time.perf_counter() - t0)
        base = flagged if k == 1 else base
        rows.append({"engine": "duckdb_sql", "factor": k, "rows": n, "flagged": flagged,
                     "flagged_equals_k_times_1x": bool(base is not None and flagged == k * base),
                     "seconds_median_of_3": float(np.median(times)), "rows_per_second": n / np.median(times)})
        print(rows[-1], flush=True)
    return rows


def rules_gx(con, rb: RuleBaseline, factors: list[int]) -> list[dict]:
    rows = []
    for k in factors:
        con.execute(replicate_sql(k))
        df = con.sql("SELECT * FROM fact_scaled").df()
        t0 = time.perf_counter()
        pred = rb.predict(df)[0]["rules_det"]
        secs = time.perf_counter() - t0
        rows.append({"engine": "great_expectations_pandas", "factor": k, "rows": len(df), "flagged": int(pred.sum()),
                     "flagged_equals_k_times_1x": None, "seconds_median_of_3": secs, "rows_per_second": len(df) / secs})
        print(rows[-1], flush=True)
    return rows


def ml_scaling(train: pd.DataFrame, test_big: pd.DataFrame, sizes: list[int], seed: int = 1) -> list[dict]:
    tuned = load_yaml("tuned_params.yaml")
    fb = FeatureBuilder(structural=True).fit(train)
    X = fb.transform(train)
    t0 = time.perf_counter()
    X_test = fb.transform(test_big)
    feat_secs = time.perf_counter() - t0
    rng = np.random.default_rng(seed)
    rows = []
    for n in sizes:
        idx = rng.choice(len(X), size=n, replace=n > len(X))
        Xn = X[idx] + rng.normal(0, 0.01, size=(n, X.shape[1])).astype(np.float32)   # jitter: no exact ties
        for name in ["iforest", "lof", "autoencoder"]:
            model = make_model(name, seed, **tuned[name]["clean"])
            t0 = time.perf_counter()
            model.fit(Xn)
            fit = time.perf_counter() - t0
            t0 = time.perf_counter()
            model.score(X_test)
            score = time.perf_counter() - t0
            rows.append({"model": name, "train_rows": n, "fit_seconds": fit, "score_rows": len(X_test),
                         "score_seconds": score, "feature_seconds_for_score_rows": feat_secs})
            print(rows[-1], flush=True)
    return rows


def main(a):
    clean = load_clean()
    dirty, _ = get_dataset(clean, 0.05, 1, "injection_base.yaml")
    test = dirty[dirty["_batch_id"] >= TRAIN_END].reset_index(drop=True)
    train = clean[clean["_batch_id"] < TRAIN_END].reset_index(drop=True)
    rb = RuleBaseline().fit(train)

    con = connect(read_only=True)
    con.register("fact_base_df", test)
    con.execute("CREATE TEMP TABLE fact_base AS SELECT * FROM fact_base_df")
    con.execute("""CREATE TEMP VIEW catalog_categories AS SELECT product_id, product_category
                   FROM warehouse.fact_order_items WHERE product_category IS NOT NULL""")
    rows = rules_sql(con, rb.profile, a.factors) + rules_gx(con, rb, a.gx_factors)
    con.execute(replicate_sql(max(a.ml_score_factor, 1)))
    test_big = con.sql("SELECT * FROM fact_scaled").df()
    con.close()

    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "scale_rules.csv", index=False)
    ml = ml_scaling(train, test_big, a.ml_sizes)
    pd.DataFrame(ml).to_csv(OUT / "scale_ml.csv", index=False)
    write_json({"environment": environment_info(), "args": vars(a)}, OUT / "scale_run_info.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--factors", type=int, nargs="*", default=[1, 10, 50, 100])
    p.add_argument("--gx-factors", type=int, nargs="*", default=[1, 5])
    p.add_argument("--ml-sizes", type=int, nargs="*", default=[50_000, 200_000, 500_000])
    p.add_argument("--ml-score-factor", type=int, default=10)
    main(p.parse_args())
