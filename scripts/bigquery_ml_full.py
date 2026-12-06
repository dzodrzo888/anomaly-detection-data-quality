"""Review extension: ML inside BigQuery with the same feature preparation as locally (all 58 features).

Next to scripts/bigquery_ml_bundle.py, which could pass only the 26 features that vary in clean training.

    python scripts/bigquery_ml_full.py export    # 58 features from dq.features, train 2017 and test 2018, seeds 1-5
    python scripts/bigquery_ml_full.py run       # upload + SQL in BigQuery (Python client, uncached)
    python scripts/bigquery_ml_full.py compare   # metrics vs labels, local AE, standardisation diagnostic
    python scripts/bigquery_ml_full.py cleanup   # delete the created tables and models

Design:
- BigQuery receives exactly the values the local models see (same FeatureBuilder: robust scaling, variance-floored
  flags, clipping to +-50).
- 32 of the 58 features are constant (= 0) in clean 2017 training data. BigQuery ML standardises every column and
  cannot take a zero-variance column (see results/bigquery_ml/attempt1_variance_floor/). An autoencoder trained on a
  constant column reconstructs it as that constant, so its contribution to the reconstruction error is x^2. That
  part is added in SQL inside BigQuery:
      score = (26 * mse_bigquery + sum(x_c^2 over the 32 constant features)) / 58
  i.e. the mean squared error over all 58 features as in the local AE. The same is done for k-means.
- Threshold: 95th percentile of the training scores, computed in SQL (same rule as locally, Decision D8).
- What remains different is BigQuery ML's own mean/sd standardisation of the 26 varying features. `compare`
  isolates it with a local PyTorch AE that uses the same standardisation and the same constant-feature term.
- Training data (clean 2017) are the same for all seeds, so the model is trained once and scores 5 test sets.

Run on 2026-12-06 (results/bigquery_ml_full/): BigQuery ML AE PR-AUC 0.514 vs local AE 0.601, contextual recall
0.06 vs 0.57 (local AE with BigQuery-style standardisation: 0.587 and 0.26).
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import pandas as pd

from dq.config import RESULTS_DIR, ROOT, environment_info, load_yaml, write_json
from dq.etl import load_clean
from dq.evaluate import recall_by_type, record_metrics
from dq.experiment import get_dataset, make_split
from dq.features import FeatureBuilder
from dq.models import make_model

BUNDLE = ROOT / "exports" / "bigquery_ml_full"
OUT = RESULTS_DIR / "bigquery_ml_full"
RATE = 0.05
SEEDS = [1, 2, 3, 4, 5]
Q = 0.95
CREATED_TABLES = ["mlf_train", "mlf_test", "mlf_scores_ae", "mlf_scores_km"]
CREATED_MODELS = ["mlf_ae", "mlf_kmeans"]


def _col(c: str) -> str:
    """BigQuery-safe column name."""
    return "f_" + "".join(ch if ch.isalnum() else "_" for ch in c)


def _matrices():
    """Train matrix (clean 2017) and per-seed test matrices, all 58 features, same builder as the experiments."""
    clean = load_clean()
    fb, train, varying, tests = None, None, None, {}
    for seed in SEEDS:
        dirty, labels = get_dataset(clean, RATE, seed, "injection_base.yaml")
        split = make_split(clean, dirty, labels)
        if fb is None:
            fb = FeatureBuilder(structural=True).fit(split.train_clean)
            train = pd.DataFrame(fb.transform(split.train_clean), columns=fb.columns_)
            varying = list(train.columns[train.std() > 1e-6])
        test = pd.DataFrame(fb.transform(split.test), columns=fb.columns_)
        tests[seed] = (split, labels, test)
    const = [c for c in fb.columns_ if c not in varying]
    assert np.allclose(train[const].to_numpy(), 0.0), "constant features must be 0 in training"
    return fb.columns_, varying, const, train, tests


def _sql(cfg: dict, varying: list[str], const: list[str], tuned: dict) -> dict[str, str]:
    ds = f"`{cfg['project']}.{cfg['dataset']}`"
    v = ", ".join(_col(c) for c in varying)
    n_all, n_var = len(varying) + len(const), len(varying)
    const_sq = " + ".join(f"POW({_col(c)}, 2)" for c in const)
    h, b = tuned["hidden"], tuned["bottleneck"]

    def scores(model: str, err: str, table: str, extra: str) -> str:
        # err = per-row error of the model on the varying features; the constant part is added in SQL
        return f"""SELECT {extra} ({n_var} * {err} + ({const_sq})) / {n_all} AS score, {err} AS err_varying
FROM ML.DETECT_ANOMALIES(MODEL {ds}.{model}, STRUCT(0.05 AS contamination), TABLE {ds}.{table})"""

    out = {
        "01_create_autoencoder": f"""CREATE OR REPLACE MODEL {ds}.mlf_ae
OPTIONS (model_type = 'AUTOENCODER', activation_fn = 'RELU', hidden_units = [{h}, {b}, {h}],
         batch_size = 512, learn_rate = 0.001, optimizer = 'ADAM', max_iterations = 40, early_stop = FALSE)
AS SELECT {v} FROM {ds}.mlf_train""",
        "02_create_kmeans": f"""CREATE OR REPLACE MODEL {ds}.mlf_kmeans
OPTIONS (model_type = 'KMEANS', num_clusters = 8, kmeans_init_method = 'KMEANS++', standardize_features = TRUE)
AS SELECT {v} FROM {ds}.mlf_train""",
    }
    for i, (model, err, name) in enumerate([("mlf_ae", "mean_squared_error", "ae"),
                                            ("mlf_kmeans", "POW(normalized_distance, 2)", "km")]):
        out[f"{3 + i:02d}_scores_{name}"] = f"""CREATE OR REPLACE TABLE {ds}.mlf_scores_{name} AS
WITH train AS ({scores(model, err, 'mlf_train', '')}),
     thr AS (SELECT APPROX_QUANTILES(score, 1000)[OFFSET({int(Q * 1000)})] AS t FROM train),
     test AS ({scores(model, err, 'mlf_test', '_row_id, seed,')})
SELECT test.*, test.score > thr.t AS is_anomaly, thr.t AS threshold FROM test CROSS JOIN thr"""
    for name in ("ae", "km"):
        out[f"0{5 if name == 'ae' else 6}_export_{name}"] = (
            f"SELECT seed, _row_id, score, err_varying, is_anomaly, threshold "
            f"FROM {ds}.mlf_scores_{name} ORDER BY seed, _row_id")
    out["07_training_info"] = f"SELECT 'autoencoder' AS model, * FROM ML.TRAINING_INFO(MODEL {ds}.mlf_ae)"
    return out


def export():
    cfg = load_yaml("bigquery.yaml")
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    cols, varying, const, train, tests = _matrices()
    rename = {c: _col(c) for c in cols}
    (BUNDLE / "data").mkdir(parents=True, exist_ok=True)
    (BUNDLE / "sql").mkdir(parents=True, exist_ok=True)
    (BUNDLE / "results").mkdir(parents=True, exist_ok=True)
    train.rename(columns=rename).astype("float64").to_parquet(BUNDLE / "data" / "mlf_train.parquet", index=False)
    parts = []
    for seed, (split, _, test) in tests.items():
        t = test.rename(columns=rename).astype("float64")
        t.insert(0, "seed", seed)
        t.insert(0, "_row_id", split.test["_row_id"].to_numpy())
        parts.append(t)
    pd.concat(parts, ignore_index=True).to_parquet(BUNDLE / "data" / "mlf_test.parquet", index=False)
    for name, q in _sql(cfg, varying, const, tuned).items():
        (BUNDLE / "sql" / f"{name}.sql").write_text(q.strip() + "\n")
    print(f"bundle -> {BUNDLE}: {len(train)} train rows, {sum(len(p) for p in parts)} test rows "
          f"({len(SEEDS)} seeds), {len(varying)} varying + {len(const)} constant = {len(cols)} features")


def _client():
    import os

    from google.cloud import bigquery
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise SystemExit("Set GOOGLE_APPLICATION_CREDENTIALS to the thesis credential "
                         "(~/.config/gcloud-thesis/application_default_credentials.json).")
    cfg = load_yaml("bigquery.yaml")
    return bigquery, bigquery.Client(project=cfg["project"], location=cfg["location"]), cfg


def run():
    import yaml
    bigquery, client, cfg = _client()
    ds = f"{cfg['project']}.{cfg['dataset']}"
    job_info = {}
    for name in ["mlf_train", "mlf_test"]:
        t0 = time.perf_counter()
        with open(BUNDLE / "data" / f"{name}.parquet", "rb") as fh:
            client.load_table_from_file(fh, f"{ds}.{name}", job_config=bigquery.LoadJobConfig(
                source_format=bigquery.SourceFormat.PARQUET,
                write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)).result()
        job_info[f"upload_{name}"] = {"seconds": round(time.perf_counter() - t0, 2),
                                      "rows": client.get_table(f"{ds}.{name}").num_rows}
        print(name, job_info[f"upload_{name}"], flush=True)
    for path in sorted((BUNDLE / "sql").glob("*.sql")):
        job = client.query(path.read_text(), job_config=bigquery.QueryJobConfig(use_query_cache=False))
        rows = job.result()
        info = {"duration_s": round((job.ended - job.started).total_seconds(), 3),
                "bytes_processed": job.total_bytes_processed, "slot_ms": job.slot_millis,
                "statement": job.statement_type}
        if "_export_" in path.stem or "training_info" in path.stem:
            df = rows.to_dataframe()
            df.to_csv(BUNDLE / "results" / f"{path.stem}.csv", index=False)
            info["result_rows"] = len(df)
        job_info[path.stem] = info
        print(path.stem, info, flush=True)
    (BUNDLE / "results" / "job_info.yaml").write_text(yaml.safe_dump(job_info, sort_keys=False))


def cleanup():
    _, client, cfg = _client()
    ds = f"{cfg['project']}.{cfg['dataset']}"
    for t in CREATED_TABLES:
        client.delete_table(f"{ds}.{t}", not_found_ok=True)
    for m in CREATED_MODELS:
        client.delete_model(f"{ds}.{m}", not_found_ok=True)
    print("deleted", CREATED_TABLES + CREATED_MODELS)


def _local(train: pd.DataFrame, test: pd.DataFrame, varying, const, tuned, zscore: bool):
    """Local AE. zscore=False: main configuration (58 features as is).
    zscore=True: imitates BigQuery ML (mean/sd standardisation of the 26 varying features, constant part added)."""
    if not zscore:
        m = make_model("autoencoder", 1, **tuned).fit(train.to_numpy(np.float32))
        tr, te = m.score(train.to_numpy(np.float32)), m.score(test.to_numpy(np.float32))
        return te, (te > np.quantile(tr, Q)).astype(int)
    mu, sd = train[varying].mean(), train[varying].std().replace(0, 1.0)
    ztr, zte = ((train[varying] - mu) / sd).to_numpy(np.float32), ((test[varying] - mu) / sd).to_numpy(np.float32)
    m = make_model("autoencoder", 1, **tuned).fit(ztr)
    n = len(varying) + len(const)
    c_tr = (train[const].to_numpy() ** 2).sum(axis=1)
    c_te = (test[const].to_numpy() ** 2).sum(axis=1)
    tr = (len(varying) * m.score(ztr) + c_tr) / n
    te = (len(varying) * m.score(zte) + c_te) / n
    return te, (te > np.quantile(tr, Q)).astype(int)


def compare():
    tuned = load_yaml("tuned_params.yaml")["autoencoder"]["clean"]
    cols, varying, const, train, tests = _matrices()
    res = BUNDLE / "results"
    bq = {name: pd.read_csv(res / f"{f}.csv") for name, f in
          [("autoencoder", "05_export_ae"), ("kmeans", "06_export_km")] if (res / f"{f}.csv").exists()}
    rows, by_type = [], []
    for seed, (split, labels, test) in tests.items():
        ids = split.test["_row_id"].to_numpy()
        k = {"rate": RATE, "seed": seed}
        local_score, local_pred = _local(train, test, varying, const, tuned, zscore=False)
        variants = {("local (PyTorch)", "AE, 58 příznaků, hlavní konfigurace"): (local_score, local_pred),
                    ("local (PyTorch)", "AE, standardizace jako BigQuery ML"):
                        _local(train, test, varying, const, tuned, zscore=True)}
        for model, df in bq.items():
            d = df[df["seed"] == seed].set_index("_row_id").loc[ids]
            pred = d["is_anomaly"].astype(str).str.lower().eq("true").astype(int).to_numpy()
            variants[("BigQuery ML", f"{model}, 58 příznaků")] = (d["score"].to_numpy(), pred)
        for (engine, model), (score, pred) in variants.items():
            both, either = (pred & local_pred).sum(), (pred | local_pred).sum()
            rows.append({**k, "engine": engine, "model": model, **record_metrics(split.y_test, pred, score),
                         "spearman_vs_local": float(pd.Series(score).corr(pd.Series(local_score), method="spearman")),
                         "jaccard_flags_vs_local": float(both / either) if either else np.nan})
            by_type.append(recall_by_type(split.test["_row_id"], pred, labels)
                           .assign(engine=engine, model=model, seed=seed))
    OUT.mkdir(parents=True, exist_ok=True)
    m = pd.DataFrame(rows)
    m.to_csv(OUT / "metrics.csv", index=False)
    rt = pd.concat(by_type)
    rt.to_csv(OUT / "recall_by_type.csv", index=False)
    summary = m.groupby(["engine", "model"])[["precision", "recall", "f1", "roc_auc", "pr_auc",
                                              "spearman_vs_local", "jaccard_flags_vs_local"]].agg(["mean", "std"])
    print(summary.round(3).to_string())
    print(rt[rt["subtype"].isin(["contextual", "collective", "point"])]
          .groupby(["engine", "model", "subtype"])["recall"].mean().round(3).to_string())
    import yaml
    job = yaml.safe_load((res / "job_info.yaml").read_text()) if (res / "job_info.yaml").exists() else {}
    write_json({"environment": environment_info(), "job_info": job, "seeds": SEEDS, "rate": RATE,
                "n_varying": len(varying), "n_constant": len(const)}, OUT / "run_info.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["export", "run", "compare", "cleanup"])
    {"export": export, "run": run, "compare": compare, "cleanup": cleanup}[p.parse_args().step]()
