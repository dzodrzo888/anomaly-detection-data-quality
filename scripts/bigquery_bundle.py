"""Phase 9 without credentials on this machine: a manual BigQuery console run.

    python scripts/bigquery_bundle.py export     # writes exports/bigquery_bundle/ (data, SQL, checklist)
    # ... upload + run the queries in the BigQuery console, save results into the bundle's results/ folder ...
    python scripts/bigquery_bundle.py compare    # compares BigQuery with GX and DuckDB, writes results/bigquery/

DuckDB runs the same generated queries on the exact Parquet files that are uploaded to BigQuery, and the
GX baseline runs on the same rows, so all three engines see identical input.
"""
from __future__ import annotations

import argparse
import time

import pandas as pd
import yaml

from dq.config import RESULTS_DIR, ROOT, TRAIN_END, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.experiment import get_dataset
from dq.ingest import connect
from dq.rules import RuleBaseline
from dq.rules.sql_rules import build_bundle_queries

BUNDLE = ROOT / "exports" / "bigquery_bundle"
TABLES = ["fact_order_items_dirty", "customers", "products", "sellers", "catalog_categories"]
OUT = RESULTS_DIR / "bigquery"

CHECKLIST = """# BigQuery console run (no credentials on the Mac)

Project `{project}`, dataset `{dataset}`, location `{location}`. Use your personal Google account in the browser.

## 1. Create the dataset
BigQuery Studio -> Explorer -> `{project}` -> three dots -> **Create dataset**
- Dataset ID: `{dataset}`
- Location: **{location}** (the 2026-10-04 run used europe-west3)

## 2. Upload the 5 tables
For each file in `data/` (three dots on `{dataset}` -> **Create table**):
- Create table from: **Upload**, select the file, File format: **Parquet**
- Table name: the file name without `.parquet` (e.g. `fact_order_items_dirty`)
- Leave schema empty (Parquet carries it) -> **Create table**

Files: {files}

## 3. Run the 3 queries
Open each file in `sql/`, paste it into a new query tab and press **Run**. Before the next query:
- **Save results -> CSV (local file)** into the bundle's `results/` folder, named exactly:
  `01_flagged_rows.csv`, `02_rule_counts.csv`, `03_batch_metrics.csv`
- Open **Job information** and copy *Duration* and *Bytes processed* into `results/job_info.yaml`.
  (To get an uncached timing, open "More -> Query settings" and untick "Use cached results".)

## 4. Back on the Mac
    .venv/bin/python scripts/bigquery_bundle.py compare

Optional clean-up afterwards: delete the dataset `{dataset}` (three dots -> Delete).
"""


def _data(clean: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    dirty, _ = get_dataset(clean, 0.05, 1, "injection_base.yaml")
    test = dirty[dirty["_batch_id"] >= TRAIN_END].reset_index(drop=True)
    con = connect(read_only=True)
    try:
        frames = {
            "fact_order_items_dirty": test,
            "customers": con.sql("SELECT customer_id FROM src_customers.customers").df(),
            "products": con.sql("SELECT product_id FROM src_catalog.products").df(),
            "sellers": con.sql("SELECT seller_id FROM src_catalog.sellers").df(),
            "catalog_categories": con.sql("SELECT product_id, product_category FROM warehouse.fact_order_items "
                                          "WHERE product_category IS NOT NULL GROUP BY ALL ORDER BY 1").df(),
        }
    finally:
        con.close()
    return test, frames


def _tables(prefix: str) -> dict[str, str]:
    t = {k: f"{prefix}{k}" for k in TABLES}
    return {"fact": t["fact_order_items_dirty"], "customers": t["customers"], "products": t["products"],
            "sellers": t["sellers"], "catalog_categories": t["catalog_categories"]}


def _profile(clean: pd.DataFrame) -> RuleBaseline:
    return RuleBaseline().fit(clean[clean["_batch_id"] < TRAIN_END])


def export():
    cfg = load_yaml("bigquery.yaml")
    clean = load_clean()
    _, frames = _data(clean)
    (BUNDLE / "data").mkdir(parents=True, exist_ok=True)
    (BUNDLE / "sql").mkdir(exist_ok=True)
    (BUNDLE / "results").mkdir(exist_ok=True)
    for name, df in frames.items():
        df.to_parquet(BUNDLE / "data" / f"{name}.parquet", index=False)
    rb = _profile(clean)
    prefix = f"`{cfg['project']}.{cfg['dataset']}`."
    for name, sql in build_bundle_queries(rb.profile, "bigquery", _tables(prefix)).items():
        (BUNDLE / "sql" / f"{name}.sql").write_text(sql.strip() + "\n")
    job_info = BUNDLE / "results" / "job_info.yaml"
    if not job_info.exists():
        job_info.write_text("# Copy from 'Job information' after each query (uncached run)\n" + yaml.safe_dump(
            {q: {"duration": "", "bytes_processed": ""} for q in
             ["01_flagged_rows", "02_rule_counts", "03_batch_metrics"]}, sort_keys=False))
    files = ", ".join(f"`{n}.parquet`" for n in frames)
    (BUNDLE / "README.md").write_text(CHECKLIST.format(files=files, **cfg))
    sizes = {p.name: f"{p.stat().st_size / 2**20:.1f} MB" for p in sorted((BUNDLE / "data").iterdir())}
    print("bundle ->", BUNDLE)
    for k, v in sizes.items():
        print(f"  data/{k:32s} {v}")


def compare():
    clean = load_clean()
    test, _ = _data(clean)
    rb = _profile(clean)

    # 1) GX on the same rows
    t0 = time.perf_counter()
    gx = rb.predict(test)[0]["rules_det"]
    gx_secs = time.perf_counter() - t0
    gx_flagged = set(gx[gx == 1].index)

    # 2) DuckDB on the exact uploaded Parquet files
    con = connect(read_only=True)
    for name in TABLES:
        con.execute(f"CREATE TEMP VIEW {name} AS SELECT * FROM read_parquet('{BUNDLE / 'data' / (name + '.parquet')}')")
    duck = {}
    for name, sql in build_bundle_queries(rb.profile, "duckdb", _tables("")).items():
        t0 = time.perf_counter()
        duck[name] = con.sql(sql).df()
        duck[name + "_seconds"] = time.perf_counter() - t0
    con.close()

    # 3) BigQuery results downloaded from the console
    res = BUNDLE / "results"
    def _result(name: str, i: int) -> pd.DataFrame:
        # accept the checklist names (01_flagged_rows.csv) or console-style names (job1.csv)
        path = res / f"{name}.csv"
        return pd.read_csv(path if path.exists() else res / f"job{i}.csv")

    bq = {n: _result(n, i) for i, n in enumerate(["01_flagged_rows", "02_rule_counts", "03_batch_metrics"], 1)}
    job = yaml.safe_load((res / "job_info.yaml").read_text()) if (res / "job_info.yaml").exists() else {}

    duck_flagged, bq_flagged = set(duck["01_flagged_rows"]["_row_id"]), set(bq["01_flagged_rows"]["_row_id"])
    rc_d = duck["02_rule_counts"].iloc[0].astype(int)
    rc_b = bq["02_rule_counts"].iloc[0].astype(int)
    rule_diff = (rc_b - rc_d.reindex(rc_b.index))
    bm_d = duck["03_batch_metrics"].set_index("_batch_id").sort_index()
    bm_b = bq["03_batch_metrics"].set_index("_batch_id").sort_index()
    bm_diff = float((bm_b - bm_d).abs().max().max())

    rows = [
        {"engine": "Great Expectations (pandas)", "flagged_rows": len(gx_flagged), "seconds": round(gx_secs, 2),
         "same_rows_as_gx": True},
        {"engine": "DuckDB SQL (Parquet)", "flagged_rows": len(duck_flagged),
         "seconds": round(duck["01_flagged_rows_seconds"], 3), "same_rows_as_gx": duck_flagged == gx_flagged},
        {"engine": "BigQuery SQL (console)", "flagged_rows": len(bq_flagged),
         "seconds": job.get("01_flagged_rows", {}).get("duration", ""), "same_rows_as_gx": bq_flagged == gx_flagged},
    ]
    OUT.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "engine_comparison.csv", index=False)
    pd.DataFrame({"duckdb": rc_d, "bigquery": rc_b}).to_csv(OUT / "rule_counts_by_engine.csv")
    bm_b.to_csv(OUT / "batch_metrics_bigquery.csv")
    bm_d.to_csv(OUT / "batch_metrics_duckdb.csv")
    write_json({"environment": environment_info(), "n_rows": len(test), "bigquery_job_info": job,
                "only_in_bigquery": sorted(bq_flagged - duck_flagged)[:50],
                "only_in_duckdb": sorted(duck_flagged - bq_flagged)[:50],
                "rule_count_differences": {k: int(v) for k, v in rule_diff.items() if v},
                "batch_metrics_max_abs_diff": bm_diff}, OUT / "run_info.json")
    print(table.to_string(index=False))
    print(f"rule counts differing between DuckDB and BigQuery: {int((rule_diff != 0).sum())}")
    print(f"batch metrics max |BigQuery - DuckDB|: {bm_diff:.2e}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["export", "compare"])
    {"export": export, "compare": compare}[p.parse_args().step]()
