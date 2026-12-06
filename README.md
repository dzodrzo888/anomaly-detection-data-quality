# Anomaly Detection for Data Quality Monitoring

Practical part of a diploma thesis on detecting data-quality anomalies in distributed data systems.
It compares a traditional rule-based baseline (Great Expectations plus statistical rules) with three
unsupervised ML detectors (Isolation Forest, Local Outlier Factor, autoencoder). The comparison runs on
e-commerce transactions from the Olist dataset, reshaped into a simulated multi-service pipeline with
labeled, injected anomalies.

## Research question

How effectively can machine-learning algorithms detect data-quality anomalies compared with traditional
rule-based approaches, and for which anomaly types is each approach better suited?

## Pipeline

```text
Olist CSVs ──> 4 source services (DuckDB schemas) ──ETL──> central landing table ──> clean reference
               src_orders, src_customers,                warehouse.fact_order_items   (frozen, 110,151 rows)
               src_catalog, src_payments                                                    │
                                                                                            ▼
                       labeled anomaly injection (19 record-level subtypes, 4 drift types, rate x seed)
                                                                                            │
         ┌──────────────────────────────────────────┬───────────────────────────────────────┤
         ▼                                          ▼                                       ▼
 Rule baseline (GX 1.x + z/modz/IQR)   ML: Isolation Forest, LOF, AE        Track B: weekly batch drift
         └─────────────────── evaluation: P / R / F1 / ROC-AUC / PR-AUC, recall per subtype ─┘
                                 same rules as SQL on DuckDB and BigQuery (equivalence check)
```

Two evaluation tracks (see `docs/decisions.md`):
- **Track A, record level:** missing values, duplicates, schema and integrity violations, outliers.
- **Track B, batch level:** drift in weekly batches, measured against a paired no-drift control.

## Quick start

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .
# data: Olist from Kaggle into data/raw/ (public download, no token needed for the zip)
curl -L -o /tmp/olist.zip https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce
unzip /tmp/olist.zip -d data/raw

.venv/bin/python -m dq.etl --reingest                   # Phase 2-4: sources, central table, clean reference
.venv/bin/python scripts/make_dataset.py --rate 0.05 --seed 1 --to-duckdb   # Phase 5: one dirty dataset
.venv/bin/pytest                                        # injector tests
.venv/bin/python scripts/tune.py                        # hyperparameters on the independent seed-0 injection
.venv/bin/python scripts/run_track_a.py                 # record-level experiments (~1 h)
.venv/bin/python scripts/run_track_b.py                 # drift experiments
.venv/bin/python scripts/bigquery_check.py [--project P] # rule equivalence GX vs DuckDB (vs BigQuery)
.venv/bin/python scripts/make_report.py                 # thesis tables and figures
```

### Review extensions (docs/decisions.md D11-D16, docs/THESIS_WRITEUP.md section 10)

```bash
.venv/bin/python scripts/tune_rules.py                  # thresholds of the extra rules, seed 0 only
.venv/bin/python scripts/tune.py --holdout              # ML tuning that never reads 2018
.venv/bin/python scripts/run_review.py all              # rules, raw features, held-out types, subtle bursts, natural anomalies
.venv/bin/python scripts/run_review.py holdout          # re-evaluate configurations whose tuning changed
.venv/bin/python scripts/scale_test.py                  # DuckDB SQL 1x-100x, GX, ML fit/score vs size
.venv/bin/python scripts/make_review_report.py          # tables r1-r7, figures r7-r8
.venv/bin/python scripts/bigquery_ml_bundle.py export   # BigQuery ML + 100x rule run: features and SQL
.venv/bin/python scripts/bigquery_ml_bundle.py run      # upload + run in BigQuery (Python client)
.venv/bin/python scripts/bigquery_ml_bundle.py compare  # metrics, agreement with the local model, scaled counts
.venv/bin/python scripts/bigquery_ml_bundle.py cleanup  # delete the created tables and models
# or run notebooks/02_bigquery_ml.ipynb, which does all four steps and keeps the outputs
.venv/bin/python scripts/bigquery_ml_full.py export     # BigQuery ML with all 58 features (constant flags added in SQL), seeds 1-5
.venv/bin/python scripts/bigquery_ml_full.py run        # upload + train AE and k-means in BigQuery ML
.venv/bin/python scripts/bigquery_ml_full.py compare    # vs local AE and a local AE with BigQuery-style standardisation
.venv/bin/python scripts/bigquery_ml_full.py cleanup
.venv/bin/python scripts/h3_iforest_features.py         # IF on all features vs three price features (H3 check)
.venv/bin/python scripts/natural_drift_figure.py        # figure r9: natural drift in the clean reference
# BigQuery needs GOOGLE_APPLICATION_CREDENTIALS pointing at a thesis-only credential, e.g.
#   CLOUDSDK_CONFIG=~/.config/gcloud-thesis gcloud auth application-default login
```
On macOS, long runs stop while the machine sleeps; prefix them with `caffeinate -i`.

## `dqmon`: the hybrid monitor as a command-line tool (Phase 11)

The experiments' best practical combination, packaged: deterministic rules (Great Expectations) plus an
autoencoder trained on trusted history. A plain OR of the two raises recall but lowers F1, so flags are tiered:

- **error**: a deterministic rule is violated (high precision; block, quarantine or fix);
- **warning**: only the ML detector fired (review queue for contextual / collective anomalies no rule expresses).

```bash
dqmon fit  --reference clean_history.parquet --out monitor.pkl     # learn rules, features, model, threshold
dqmon scan new_batch.parquet --monitor monitor.pkl --out report/   # report/rows.csv + report/summary.md
dqmon rules --monitor monitor.pkl                                  # the rules it checks, in plain text
dqmon demo                                                         # fit on clean 2017, scan injected 2018
```

Each row of `rows.csv` carries `severity`, the violated rules and their data-quality dimension, the ML score and
the most deviating features (e.g. `drv_price_vs_category=+5.4`), so every alert can be explained.
The tool expects this project's landing-table schema; a configurable schema is future work and outside the
thesis claims. The Olist data is licensed for non-commercial use only.

## Repository layout

```text
configs/          injection, drift and experiment configs; tuned_params.yaml is generated
docs/             decisions.md (design log), natural_issues.md (profiling), PROGRESS.md (status + findings)
notebooks/        01_profiling.ipynb, 02_bigquery_ml.ipynb (BigQuery ML + rules at scale)
sql/duckdb/       ETL and clean-reference SQL; generated rule SQL
sql/bigquery/     generated BigQuery rule SQL
src/dq/
  ingest.py       raw CSV -> 4 source-service schemas
  etl.py          central table + clean reference
  inject/         missing.py, duplicates.py, schema.py, outliers.py, drift.py, novel.py (held-out types)
  rules/          GX suite, learned rule profile, SQL rule generator
  features.py     feature engineering for the ML detectors
  models/         iforest.py, lof.py, autoencoder.py
  drift_detect.py batch-level drift detectors
  evaluate.py     metrics
scripts/          make_dataset, tune, run_track_a, run_track_b, bigquery_check, make_report
results/          tables/*.md, figures/*.png, track_a/, track_b/, bigquery/, review/
tests/            injector unit tests
```

## Technologies

Python 3.12, DuckDB, Google BigQuery, Great Expectations 1.x, scikit-learn, PyTorch, pandas.
Exact versions are in `requirements.txt` and in every `results/*/run_info.json`.

## Data licence

Olist Brazilian E-Commerce Public Dataset (Kaggle), CC BY-NC-SA 4.0. Non-commercial use only.
