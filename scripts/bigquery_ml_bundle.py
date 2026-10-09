"""Review extension (D16): ML inside the warehouse (BigQuery ML) and the rule SQL at 10x / 100x scale in
BigQuery, as one manual console run.

    python scripts/bigquery_ml_bundle.py export    # writes exports/bigquery_ml_bundle/ (data, SQL, checklist)
    # ... upload + run the SQL in the BigQuery console, save the results into the bundle's results/ folder ...
    python scripts/bigquery_ml_bundle.py compare   # metrics vs labels, agreement with the local autoencoder

What runs in BigQuery: an autoencoder with the tuned clean-regime shape (hidden 32, bottleneck 16) and a
k-means detector, trained on the clean 2017 feature matrix; ML.DETECT_ANOMALIES with contamination = 0.05
flags test rows above the 95th percentile of the training error, i.e. the same rule as Decision D8.

The feature matrix is computed locally by dq.features (the same features as the experiments) and uploaded,
so BigQuery and the local model see identical inputs.

Scale: BigQuery replicates the uploaded 5 % test table 10x and 100x itself (console uploads are limited to
100 MB), with the same id rewriting as scripts/scale_test.py (md5 of valid order ids, suffix for malformed
ones), and runs the generated rule SQL on them. The flagged counts must equal DuckDB's exactly. BigQuery ML standardises every numeric column itself;
a column that is constant in training (e.g. a null flag that never occurs) would lose its signal, so such
columns get N(0, 1e-3) noise in the TRAINING table only - the same variance floor dq.features uses.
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

## 2b. Scale (needs the 5 rule-run tables from exports/bigquery_bundle/ in `{dataset}`; re-upload them if the
dataset was deleted after the 2026-10-04 run: `.venv/bin/python scripts/bigquery_bundle.py export`)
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


def _matrices():
    clean = load_clean()
    dirty, labels = get_dataset(clean, 0.05, SEED, "injection_base.yaml")
    split = make_split(clean, dirty, labels)
    fb = FeatureBuilder(structural=True).fit(split.train_clean)
    cols = fb.columns_
    train = pd.DataFrame(fb.transform(split.train_clean), columns=cols)
    test = pd.DataFrame(fb.transform(split.test), columns=cols)
    return split, labels, train, test


def export():
    cfg = load_yaml("bigquery.yaml")
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    split, _, train, test = _matrices()
    rng = np.random.default_rng(SEED)
    flat = train.std() < 1e-3
    train_bq = train.copy()
    train_bq.loc[:, flat] += rng.normal(0, 1e-3, size=(len(train_bq), int(flat.sum()))).astype(np.float32)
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
         batch_size = 512, learning_rate = 0.001, optimizer = 'ADAM', max_iterations = 40,
         early_stop = TRUE, data_split_method = 'RANDOM', data_split_eval_fraction = 0.1)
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
FROM {ds}.fact_order_items_dirty, UNNEST(GENERATE_ARRAY(0, {k - 1})) AS r"""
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
    print(f"bundle -> {BUNDLE}  ({len(train)} train rows, {len(test)} test rows, {train.shape[1]} features, "
          f"{int(flat.sum())} constant training columns floored)")


def compare():
    split, labels, train, test = _matrices()
    res = BUNDLE / "results"
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    local = make_model("autoencoder", SEED, **tuned).fit(train.to_numpy(np.float32))
    local_score = local.score(test.to_numpy(np.float32))
    local_pred = (local_score > np.quantile(local.score(train.to_numpy(np.float32)), 1 - CONTAMINATION)).astype(int)
    ids = split.test["_row_id"].to_numpy()
    rows, by_type = [], []
    k = {"rate": 0.05, "seed": SEED}
    m = record_metrics(split.y_test, local_pred, local_score)
    rows.append({**k, "engine": "local (PyTorch)", "model": "autoencoder", **m})
    by_type.append(recall_by_type(split.test["_row_id"], local_pred, labels).assign(engine="local", model="autoencoder"))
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
        rows.append({**k, "engine": "BigQuery ML", "model": model, **m, **extra})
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
    p.add_argument("step", choices=["export", "compare"])
    {"export": export, "compare": compare}[p.parse_args().step]()
