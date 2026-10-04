"""Phase 9: run the same deterministic rule check on three engines and compare the row-level results.

    python scripts/bigquery_check.py                                   # GX vs DuckDB SQL (local only)
    python scripts/bigquery_check.py --project MY_PROJECT --dataset dq_thesis   # + BigQuery

The BigQuery run uploads the dirty 5 % dataset and the source master data to `<project>.<dataset>`,
runs the generated SQL there and compares the per-row flags with GX and DuckDB. It also writes the
generated SQL to sql/duckdb/ and sql/bigquery/ for the appendix.

BigQuery is used to REPRESENT the cloud warehouse layer (Section 4.3); timings are reported as
observations, not as a performance benchmark.
"""
from __future__ import annotations

import argparse
import time

import pandas as pd

from dq.config import RESULTS_DIR, ROOT, TRAIN_END, environment_info, write_json
from dq.etl import load_clean
from dq.experiment import get_dataset
from dq.ingest import connect
from dq.rules import RuleBaseline
from dq.rules.sql_rules import build_batch_metrics_sql, build_rule_sql

OUT = RESULTS_DIR / "bigquery"


def run_duckdb(profile: dict, test: pd.DataFrame) -> tuple[pd.DataFrame, float, str]:
    con = connect(read_only=True)
    con.register("fact_test", test)
    con.execute("""CREATE TEMP VIEW catalog_categories AS
                   SELECT product_id, product_category FROM warehouse.fact_order_items WHERE product_category IS NOT NULL""")
    sql = build_rule_sql(profile, "duckdb", {"fact": "fact_test", "customers": "src_customers.customers",
                                             "products": "src_catalog.products", "sellers": "src_catalog.sellers",
                                             "catalog_categories": "catalog_categories"})
    t0 = time.perf_counter()
    out = con.sql(sql).df()
    secs = time.perf_counter() - t0
    con.close()
    return out.set_index("_row_id").sort_index(), secs, sql


def run_bigquery(profile: dict, test: pd.DataFrame, project: str, dataset: str, location: str):
    import os

    from google.cloud import bigquery
    # Never fall back to the machine's default (work) gcloud login: the thesis uses its own credential,
    # e.g. a personal-account ADC file that impersonates the dq-thesis service account.
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise SystemExit("Set GOOGLE_APPLICATION_CREDENTIALS to the thesis credential file "
                         "(e.g. ~/.config/gcloud-thesis/application_default_credentials.json).")
    client = bigquery.Client(project=project, location=location)
    client.create_dataset(f"{project}.{dataset}", exists_ok=True)
    con = connect(read_only=True)
    uploads = {
        "fact_order_items_dirty": test,
        "customers": con.sql("SELECT customer_id FROM src_customers.customers").df(),
        "products": con.sql("SELECT product_id FROM src_catalog.products").df(),
        "sellers": con.sql("SELECT seller_id FROM src_catalog.sellers").df(),
        "catalog_categories": con.sql("SELECT product_id, product_category FROM warehouse.fact_order_items "
                                      "WHERE product_category IS NOT NULL GROUP BY ALL").df(),
    }
    con.close()
    t_up = time.perf_counter()
    for name, df in uploads.items():
        job = client.load_table_from_dataframe(
            df, f"{project}.{dataset}.{name}",
            job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"))
        job.result()
    upload_secs = time.perf_counter() - t_up
    t = {k: f"`{project}.{dataset}.{k}`" for k in uploads}
    sql = build_rule_sql(profile, "bigquery", {"fact": t["fact_order_items_dirty"], "customers": t["customers"],
                                               "products": t["products"], "sellers": t["sellers"],
                                               "catalog_categories": t["catalog_categories"]})
    job = client.query(sql, job_config=bigquery.QueryJobConfig(use_query_cache=False))
    out = job.result().to_dataframe()
    info = {"upload_seconds": upload_secs,
            "query_seconds": (job.ended - job.started).total_seconds(),
            "bytes_processed": job.total_bytes_processed, "slot_millis": job.slot_millis}
    batch = client.query(build_batch_metrics_sql("bigquery", t["fact_order_items_dirty"])).result().to_dataframe()
    return out.set_index("_row_id").sort_index(), info, sql, batch


def main(a):
    clean = load_clean()
    dirty, labels = get_dataset(clean, 0.05, 1, "injection_base.yaml")
    test = dirty[dirty["_batch_id"] >= TRAIN_END].reset_index(drop=True)

    rb = RuleBaseline().fit(clean[clean["_batch_id"] < TRAIN_END])
    t0 = time.perf_counter()
    preds, _, _ = rb.predict(test)
    gx_secs = time.perf_counter() - t0
    gx = preds["rules_det"].sort_index()

    duck, duck_secs, duck_sql = run_duckdb(rb.profile, test)
    (ROOT / "sql" / "duckdb" / "rule_checks.generated.sql").write_text(duck_sql)
    con = connect(read_only=True)
    con.register("fact_test", test)
    duck_batch = con.sql(build_batch_metrics_sql("duckdb", "fact_test")).df()
    con.close()

    rows = [{"engine": "great_expectations (pandas)", "flagged": int(gx.sum()), "seconds": gx_secs,
             "agreement_with_gx": 1.0},
            {"engine": "duckdb sql", "flagged": int(duck["any_violation"].sum()), "seconds": duck_secs,
             "agreement_with_gx": float((duck["any_violation"].astype(int) == gx.loc[duck.index]).mean())}]
    disagreements = duck.index[duck["any_violation"].astype(int) != gx.loc[duck.index]]
    extra = {}
    if a.project:
        bq, info, bq_sql, bq_batch = run_bigquery(rb.profile, test, a.project, a.dataset, a.location)
        (ROOT / "sql" / "bigquery" / "rule_checks.generated.sql").write_text(bq_sql)
        rows.append({"engine": "bigquery sql", "flagged": int(bq["any_violation"].sum()),
                     "seconds": info["query_seconds"],
                     "agreement_with_gx": float((bq["any_violation"].astype(int) == gx.loc[bq.index]).mean())})
        extra = {"bigquery": info, "bq_vs_duckdb_identical": bool((bq["any_violation"] == duck["any_violation"]).all()),
                 "batch_metrics_max_abs_diff": float((bq_batch.set_index("_batch_id") -
                                                      duck_batch.set_index("_batch_id")).abs().max().max())}
    else:
        (ROOT / "sql" / "bigquery" / "rule_checks.generated.sql").write_text(
            build_rule_sql(rb.profile, "bigquery", {k: f"`PROJECT.DATASET.{k}`" for k in
                                                    ["fact", "customers", "products", "sellers", "catalog_categories"]}))
    OUT.mkdir(parents=True, exist_ok=True)
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "engine_comparison.csv", index=False)
    duck_batch.to_csv(OUT / "batch_metrics_duckdb.csv", index=False)
    write_json({"environment": environment_info(), "n_rows": len(test), "disagreements_gx_duckdb": len(disagreements),
                "disagreement_row_ids_sample": disagreements[:20].tolist(), **extra}, OUT / "run_info.json")
    print(res.to_string(index=False))
    print(f"GX vs DuckDB disagreements: {len(disagreements)}")
    if extra:
        print(extra)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--project", help="defaults to configs/bigquery.yaml when --use-config is given")
    p.add_argument("--use-config", action="store_true")
    p.add_argument("--dataset", default="dq_thesis")
    p.add_argument("--location", default="EU")
    args = p.parse_args()
    if args.use_config:
        from dq.config import load_yaml
        bq = load_yaml("bigquery.yaml")
        args.project, args.dataset, args.location = bq["project"], bq["dataset"], bq["location"]
    main(args)
