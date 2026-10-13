"""Review extension (D16): ML inside the warehouse (BigQuery ML) and the rule SQL at 10x / 100x scale in
BigQuery.

    python scripts/bigquery_ml_bundle.py export    # writes exports/bigquery_ml_bundle/ (data, SQL, checklist)
    python scripts/bigquery_ml_bundle.py run       # uploads + runs the SQL with the Python client, saves results
    python scripts/bigquery_ml_bundle.py compare   # metrics vs labels, agreement with the local autoencoder
    python scripts/bigquery_ml_bundle.py cleanup   # deletes the tables and models `run` created

`run` needs GOOGLE_APPLICATION_CREDENTIALS pointing at the thesis credential (never the machine's default
gcloud login). The console checklist in the bundle's README does the same steps by hand.

What runs in BigQuery: an autoencoder with the tuned clean-regime shape (hidden 32, bottleneck 16) and a
k-means detector, trained on the clean 2017 feature matrix; ML.DETECT_ANOMALIES with contamination = 0.05
flags test rows above the 95th percentile of the training error, i.e. the same rule as Decision D8.

The feature matrix is computed locally by dq.features (the same features as the experiments) and uploaded,
so BigQuery and the local model see identical inputs.

Scale: BigQuery replicates the uploaded 5 % test table 10x and 100x itself (console uploads are limited to
100 MB), with the same id rewriting as scripts/scale_test.py (md5 of valid order ids, suffix for malformed
ones), and runs the generated rule SQL on them. The flagged counts must equal DuckDB's exactly.

Inputs: BigQuery ML standardises every numeric column itself, so a column that is constant in the clean training
data (32 of the 58 features: flags that never fire in 2017) cannot be passed as is. A first run gave those columns
N(0, 1e-3) noise; BigQuery's standardisation turned them into 32 unit-variance noise columns the autoencoder could not
reconstruct, and any test row with such a flag scored ~30,000 standard deviations out, drowning every subtle signal
(contextual recall 0.00; archived in results/bigquery_ml/attempt1_variance_floor/). The comparison therefore uses the
26 columns that vary in training, for BOTH engines: BigQuery ML is compared with a local autoencoder trained on exactly
the same 26 columns (and, for context, with the full 58-feature local model). Training budget: 40 iterations without
early stopping in BigQuery (its default stopping rule halted after 11 iterations in the first run).
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from dq.config import RESULTS_DIR, ROOT, TRAIN_END, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.evaluate import recall_by_type, record_metrics
from dq.experiment import get_dataset, make_split
from dq.features import FeatureBuilder
from dq.models import make_model
from dq.rules import RuleBaseline
from dq.rules.sql_rules import build_rule_sql

BUNDLE = ROOT / "exports" / "bigquery_ml_bundle"
OUT = RESULTS_DIR / "bigquery_ml"
CONTAMINATION = 0.05
SEED = 1
SCALE_FACTORS = [10, 100]
FACT = "fact_order_items"   # the 5 % / seed-1 test table uploaded for the 2026-10-04 rule run (checked identical)
RESULT_FILES = {"03_detect_autoencoder", "04_detect_kmeans", "05_training_info",
                "08_rules_scaled_10", "09_rules_scaled_100"}
CREATED_TABLES = ["ml_train_features", "ml_test_features"] + [f"fact_scaled_{k}" for k in SCALE_FACTORS]
CREATED_MODELS = ["ae_clean", "kmeans_clean"]
ID_RE = "^[0-9a-f]{32}$"

CHECKLIST = """# BigQuery ML console run (review extension D16)

Project `{project}`, dataset `{dataset}` (same as the rule run), location `{location}`.

## 1. Upload 2 tables (three dots on `{dataset}` -> Create table -> Upload, format Parquet, schema empty)
- `data/ml_train_features.parquet` -> table `ml_train_features`
- `data/ml_test_features.parquet`  -> table `ml_test_features`

## 2. Run the SQL files in order (one query tab each)
- `sql/01_create_autoencoder.sql`  (training takes a few minutes; wait until it finishes)
- `sql/02_create_kmeans.sql`
- `sql/03_detect_autoencoder.sql`  -> Save results -> CSV (local file) -> `results/03_detect_autoencoder.csv`
- `sql/04_detect_kmeans.sql`       -> Save results -> CSV (local file) -> `results/04_detect_kmeans.csv`
- `sql/05_training_info.sql`       -> Save results -> CSV (local file) -> `results/05_training_info.csv`

(Or skip the console: `scripts/bigquery_ml_bundle.py run` does steps 1-2b with the Python client.)

## 2b. Scale (needs the 5 rule-run tables from exports/bigquery_bundle/ in `{dataset}`, fact table
`fact_order_items`; re-upload them if the dataset was deleted after the 2026-10-04 run)
- `sql/06_create_scaled_10.sql`, `sql/07_create_scaled_100.sql` (create 0.6 M and 6.1 M row tables)
- Turn OFF cached results (More -> Query settings), then run
  `sql/08_rules_scaled_10.sql`  -> save as `results/08_rules_scaled_10.csv`
  `sql/09_rules_scaled_100.sql` -> save as `results/09_rules_scaled_100.csv`

Copy *Duration*, *Bytes processed* and *Slot milliseconds* of each job from "Job information" into
`results/job_info.yaml`. BigQuery ML model training is billed by bytes processed; the tables are small.

## 3. Back on the Mac
    .venv/bin/python scripts/bigquery_ml_bundle.py compare

Clean-up afterwards: delete the two models and two tables (or the whole dataset).
"""


def _matrices(varying_only: bool = False):
    """Feature matrices of the 5 % / seed-1 split; varying_only keeps the columns that vary in clean training."""
    clean = load_clean()
    dirty, labels = get_dataset(clean, 0.05, SEED, "injection_base.yaml")
    split = make_split(clean, dirty, labels)
    fb = FeatureBuilder(structural=True).fit(split.train_clean)
    cols = fb.columns_
    train = pd.DataFrame(fb.transform(split.train_clean), columns=cols)
    test = pd.DataFrame(fb.transform(split.test), columns=cols)
    if varying_only:
        keep = train.columns[train.std() > 1e-6]
        train, test = train[keep], test[keep]
    return split, labels, train, test


def export():
    cfg = load_yaml("bigquery.yaml")
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    split, _, train_full, _ = _matrices()
    split, _, train, test = _matrices(varying_only=True)
    train_bq = train.copy()
    test_bq = test.copy()
    test_bq.insert(0, "_row_id", split.test["_row_id"].to_numpy())
    for d in ("data", "sql", "results"):
        (BUNDLE / d).mkdir(parents=True, exist_ok=True)
    train_bq.astype("float64").to_parquet(BUNDLE / "data" / "ml_train_features.parquet", index=False)
    test_bq.astype({c: "float64" for c in test.columns}).to_parquet(BUNDLE / "data" / "ml_test_features.parquet",
                                                                    index=False)
    ds = f"`{cfg['project']}.{cfg['dataset']}`"
    h, b = tuned["hidden"], tuned["bottleneck"]
    sql = {
        "01_create_autoencoder": f"""CREATE OR REPLACE MODEL {ds}.ae_clean
OPTIONS (model_type = 'AUTOENCODER', activation_fn = 'RELU', hidden_units = [{h}, {b}, {h}],
         batch_size = 512, learn_rate = 0.001, optimizer = 'ADAM', max_iterations = 40, early_stop = FALSE)
AS SELECT * FROM {ds}.ml_train_features""",
        "02_create_kmeans": f"""CREATE OR REPLACE MODEL {ds}.kmeans_clean
OPTIONS (model_type = 'KMEANS', num_clusters = 8, kmeans_init_method = 'KMEANS++', standardize_features = TRUE)
AS SELECT * FROM {ds}.ml_train_features""",
        "03_detect_autoencoder": f"""SELECT _row_id, is_anomaly, mean_squared_error
FROM ML.DETECT_ANOMALIES(MODEL {ds}.ae_clean, STRUCT({CONTAMINATION} AS contamination),
                         TABLE {ds}.ml_test_features)
ORDER BY _row_id""",
        "04_detect_kmeans": f"""SELECT _row_id, is_anomaly, normalized_distance
FROM ML.DETECT_ANOMALIES(MODEL {ds}.kmeans_clean, STRUCT({CONTAMINATION} AS contamination),
                         TABLE {ds}.ml_test_features)
ORDER BY _row_id""",
        "05_training_info": f"""SELECT 'autoencoder' AS model, * FROM ML.TRAINING_INFO(MODEL {ds}.ae_clean)""",
    }
    rb = RuleBaseline().fit(split.train_clean)
    for i, k in enumerate(SCALE_FACTORS):
        sql[f"{6 + i:02d}_create_scaled_{k}"] = f"""CREATE OR REPLACE TABLE {ds}.fact_scaled_{k} AS
SELECT * REPLACE (
  _row_id + r * 10000000 AS _row_id,
  CASE WHEN r = 0 THEN order_id
       WHEN REGEXP_CONTAINS(order_id, r'{ID_RE}') THEN TO_HEX(MD5(CONCAT(order_id, '#', CAST(r AS STRING))))
       ELSE CONCAT(order_id, '#', CAST(r AS STRING)) END AS order_id)
FROM {ds}.fact_order_items, UNNEST(GENERATE_ARRAY(0, {k - 1})) AS r"""
    for i, k in enumerate(SCALE_FACTORS):
        rules = build_rule_sql(rb.profile, "bigquery", {
            "fact": f"{ds}.fact_scaled_{k}", "customers": f"{ds}.customers", "products": f"{ds}.products",
            "sellers": f"{ds}.sellers", "catalog_categories": f"{ds}.catalog_categories"})
        sql[f"{8 + i:02d}_rules_scaled_{k}"] = (f"SELECT {k} AS factor, COUNT(*) AS n_rows, "
                                               f"COUNTIF(any_violation) AS flagged FROM ({rules}) AS r")
    for name, q in sql.items():
        (BUNDLE / "sql" / f"{name}.sql").write_text(q.strip() + "\n")
    job = BUNDLE / "results" / "job_info.yaml"
    if not job.exists():
        job.write_text("# Copy from 'Job information' after each query (uncached)\n" + "".join(
            f"{n}: {{duration: '', bytes_processed: '', slot_ms: ''}}\n" for n in sql))
    (BUNDLE / "README.md").write_text(CHECKLIST.format(**cfg))
    print(f"bundle -> {BUNDLE}  ({len(train)} train rows, {len(test)} test rows, {train.shape[1]} of "
          f"{train_full.shape[1]} features vary in training and are used)")


def _client():
    import os

    from google.cloud import bigquery
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise SystemExit("Set GOOGLE_APPLICATION_CREDENTIALS to the thesis credential "
                         "(~/.config/gcloud-thesis/application_default_credentials.json).")
    cfg = load_yaml("bigquery.yaml")
    return bigquery, bigquery.Client(project=cfg["project"], location=cfg["location"]), cfg


def run():
    """Upload the feature tables and run every SQL file of the bundle in order (uncached), saving results."""
    import time

    import yaml
    bigquery, client, cfg = _client()
    ds = f"{cfg['project']}.{cfg['dataset']}"
    client.get_table(f"{ds}.{FACT}")      # the rule-run tables must still exist
    job_info = {}
    for name in ["ml_train_features", "ml_test_features"]:
        t0 = time.perf_counter()
        with open(BUNDLE / "data" / f"{name}.parquet", "rb") as fh:
            job = client.load_table_from_file(fh, f"{ds}.{name}", job_config=bigquery.LoadJobConfig(
                source_format=bigquery.SourceFormat.PARQUET,
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE))
        job.result()
        job_info[f"upload_{name}"] = {"seconds": round(time.perf_counter() - t0, 2),
                                      "rows": client.get_table(f"{ds}.{name}").num_rows}
        print(f"uploaded {name}: {job_info[f'upload_{name}']}", flush=True)
    for path in sorted((BUNDLE / "sql").glob("*.sql")):
        name = path.stem
        job = client.query(path.read_text(), job_config=bigquery.QueryJobConfig(use_query_cache=False))
        rows = job.result()
        info = {"duration_s": round((job.ended - job.started).total_seconds(), 3),
                "bytes_processed": job.total_bytes_processed, "bytes_billed": job.total_bytes_billed,
                "slot_ms": job.slot_millis, "statement": job.statement_type}
        if name in RESULT_FILES:
            df = rows.to_dataframe()
            df.to_csv(BUNDLE / "results" / f"{name}.csv", index=False)
            info["result_rows"] = len(df)
        job_info[name] = info
        print(f"{name}: {info}", flush=True)
    (BUNDLE / "results" / "job_info.yaml").write_text(
        "# Written by scripts/bigquery_ml_bundle.py run (Python client, uncached queries)\n"
        + yaml.safe_dump(job_info, sort_keys=False))


def cleanup():
    """Delete what `run` created; the five rule-run tables are left in place."""
    _, client, cfg = _client()
    ds = f"{cfg['project']}.{cfg['dataset']}"
    for t in CREATED_TABLES:
        client.delete_table(f"{ds}.{t}", not_found_ok=True)
    for m in CREATED_MODELS:
        client.delete_model(f"{ds}.{m}", not_found_ok=True)
    print("deleted", CREATED_TABLES + CREATED_MODELS)


def _local_autoencoder(train: pd.DataFrame, test: pd.DataFrame, tuned: dict):
    model = make_model("autoencoder", SEED, **tuned).fit(train.to_numpy(np.float32))
    score = model.score(test.to_numpy(np.float32))
    pred = (score > np.quantile(model.score(train.to_numpy(np.float32)), 1 - CONTAMINATION)).astype(int)
    return score, pred


def compare():
    split, labels, train_full, test_full = _matrices()
    _, _, train, test = _matrices(varying_only=True)
    res = BUNDLE / "results"
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    ids = split.test["_row_id"].to_numpy()
    rows, by_type = [], []
    k = {"rate": 0.05, "seed": SEED}
    local_score, local_pred = _local_autoencoder(train, test, tuned)       # same 26 columns as BigQuery
    for engine, model, (score, pred), cols in [
            ("local (PyTorch)", "autoencoder, same columns", (local_score, local_pred), train.shape[1]),
            ("local (PyTorch)", "autoencoder, all features", _local_autoencoder(train_full, test_full, tuned),
             train_full.shape[1])]:
        rows.append({**k, "engine": engine, "model": model, "n_features": cols,
                     **record_metrics(split.y_test, pred, score)})
        by_type.append(recall_by_type(split.test["_row_id"], pred, labels).assign(engine="local", model=model))
    for fname, model, score_col in [("03_detect_autoencoder", "autoencoder", "mean_squared_error"),
                                    ("04_detect_kmeans", "kmeans", "normalized_distance")]:
        path = res / f"{fname}.csv"
        if not path.exists():
            print(f"missing {path}; skipped")
            continue
        bq = pd.read_csv(path).set_index("_row_id").loc[ids]
        pred = bq["is_anomaly"].astype(str).str.lower().eq("true").astype(int).to_numpy()
        score = bq[score_col].to_numpy()
        m = record_metrics(split.y_test, pred, score)
        extra = {}
        if model == "autoencoder":
            extra = {"spearman_vs_local": float(pd.Series(score).corr(pd.Series(local_score), method="spearman")),
                     "flag_agreement_vs_local": float((pred == local_pred).mean())}
        rows.append({**k, "engine": "BigQuery ML", "model": model, "n_features": train.shape[1], **m, **extra})
        by_type.append(recall_by_type(split.test["_row_id"], pred, labels).assign(engine="bigquery", model=model))
    scale = []
    duck = pd.read_csv(RESULTS_DIR / "review" / "scale_rules.csv").query("engine == 'duckdb_sql'")
    base = int(duck.loc[duck["factor"] == 1, "flagged"].iloc[0])
    for i, k in enumerate(SCALE_FACTORS):
        path = res / f"{8 + i:02d}_rules_scaled_{k}.csv"
        if path.exists():
            r = pd.read_csv(path).iloc[0]
            scale.append({"factor": k, "n_rows": int(r["n_rows"]), "flagged_bigquery": int(r["flagged"]),
                          "flagged_expected": k * base, "identical": int(r["flagged"]) == k * base})
    OUT.mkdir(parents=True, exist_ok=True)
    if scale:
        pd.DataFrame(scale).to_csv(OUT / "scale_bigquery.csv", index=False)
        print(pd.DataFrame(scale).to_string(index=False))
    pd.DataFrame(rows).to_csv(OUT / "metrics.csv", index=False)
    pd.concat(by_type).to_csv(OUT / "recall_by_type.csv", index=False)
    import yaml
    job = yaml.safe_load((res / "job_info.yaml").read_text()) if (res / "job_info.yaml").exists() else {}
    write_json({"environment": environment_info(), "job_info": job, "n_test": len(ids)}, OUT / "run_info.json")
    print(pd.DataFrame(rows).round(3).to_string(index=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["export", "run", "compare", "cleanup"])
    {"export": export, "run": run, "compare": compare, "cleanup": cleanup}[p.parse_args().step]()
