# Thesis Practical Part: Roadmap

**Topic:** Anomaly detection for data quality monitoring in distributed data systems
**Core comparison:** Great Expectations (rules/statistics) vs Isolation Forest vs LOF vs Autoencoder
**Data:** Olist Brazilian E-Commerce (recommended, see section 2), reshaped into a simulated distributed pipeline, with injected labeled anomalies
**Stack:** Python, DuckDB (local), BigQuery (cloud layer), Great Expectations, scikit-learn, PyOD

---

## 1. Big picture: the 11 steps

| # | Phase | Output | Rough time |
|---|-------|--------|-----------|
| 0 | Lock design decisions | 1-page decision log, assignment amendment (autoencoders) | 2-3 days |
| 1 | Environment and repo | Reproducible project skeleton | 1-2 days |
| 2 | Acquire and profile the dataset | Profiling notebook, list of natural quality issues | 3-5 days |
| 3 | Build the simulated distributed pipeline | 4 "source services" in DuckDB + ETL into a central table | 1 week |
| 4 | Create the clean reference dataset | Frozen, versioned "clean" table | 2-3 days |
| 5 | Anomaly injection framework | Injector library + label table + configs | 1-1.5 weeks |
| 6 | Rule-based baseline (Great Expectations + z-score/IQR) | Expectation suite, record-level predictions | 1 week |
| 7 | ML detectors (IF, LOF, Autoencoder) | Feature pipeline + 3 scored models | 1.5-2 weeks |
| 8 | Experiments and evaluation | Result tables per anomaly type, per injection rate, multi-seed | 1-1.5 weeks |
| 9 | BigQuery layer | Same data and one batch check running in BigQuery | 3-5 days |
| 10 | Write the practical chapters, discussion, limitations | Thesis chapters 5-9 content | ongoing, 3-4 weeks |
| 11 | (Optional) Package as a small open-source tool | CLI/library for the startup angle | only if time remains |

Phases 0-5 are detailed below because they unblock everything else. Phases 6-11 are outlined in section 8.

---

## 2. Dataset recommendation

### Primary choice: Olist Brazilian E-Commerce Public Dataset (Kaggle)

- Link: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- About 100k real orders from 2016 to 2018, from multiple marketplaces in Brazil.
- Delivered as **multiple relational tables** (orders, order items, customers, payments, products, sellers, reviews, geolocation, category translation). This is the key reason it fits your thesis: the tables map naturally onto independent "services" that feed a central store, so you do not have to fake the distributed structure.
- Real data, so it has realistic distributions, skew, seasonality and categorical structure, which matters for LOF and Isolation Forest. A fully synthetic dataset tends to be too clean and too uniform.
- It supports every constraint type in your Section 2.2.3: key dependencies (order_id), inclusion dependencies (customer_id, product_id, seller_id), functional dependencies (product_id -> category) and cross-attribute rules (delivered after purchased, payment ~ price + freight).
- Small enough to run on a laptop and in the BigQuery free tier.

**Caveats to handle in the thesis:**
1. It already contains natural quality quirks (for example, missing delivery timestamps for cancelled or undelivered orders, which are *legitimate* nulls). Profile first and build a clean reference (Phase 4), otherwise your "ground truth" is contaminated.
2. The customers table has a `customer_id` / `customer_unique_id` distinction that surprises people. Read the dataset description before joining.
3. Check the license on the Kaggle page. As far as I know it is a non-commercial license, which is fine for a thesis but matters if you later demo the startup tool on it.

### Alternatives (and why they are second choice)

| Dataset | Pros | Cons |
|---------|------|------|
| **E-Commerce U.S. Dataset (2019-2025, 1M rows)**, https://www.kaggle.com/datasets/limjeongeun/synthetic-u-s-e-commerce-dataset-1m-orders | Multi-table, 1M orders, good for a BigQuery scale experiment | Synthetic, so distributions are likely too regular |
| **Ecommerce Order & Supply Chain Dataset**, https://www.kaggle.com/datasets/bytadit/ecommerce-order-dataset | Multi-table, order and payment structure | Appears to be derived from Olist-style data, so little benefit over Olist itself |
| **UCI Online Retail II** (from memory, please verify) | Real transactions, about 1M rows, classic in the literature | Single flat table, so the distributed framing needs much more artificial work |

**Suggested strategy:** Olist as the main dataset for all experiments. Optionally use the 1M-row synthetic one only for a "does it scale in BigQuery" demonstration in Phase 9.

---

## 3. Phase 0: Lock design decisions (do this first)

These choices change your code, so settle them before writing any. Write each down in `docs/decisions.md` with one line of justification, which also feeds the methodology chapter.

### Decision 1: Autoencoders in scope or not
Your methodology document currently says both "two classical algorithms ... and autoencoders" and "autoencoder ... as a stretch goal". Your Chapter 3 already describes autoencoders, and the official assignment is not yet approved, so this is the moment to amend it. **Recommendation:** include them in the assignment as a third ML method; you can always say "minimum viable = IF + LOF, autoencoder extends it".

### Decision 2: What is the unit of detection?
This is the most important design question. Your five anomaly types live at different levels:

| Anomaly | Natural level |
|---------|--------------|
| Missing values | record |
| Duplicates | record (needs context: other records with the same key) |
| Schema/integrity violations | record |
| Statistical outliers | record |
| Drift | **batch** (a time window, not a single row) |

**Recommendation:** two evaluation tracks.
- **Track A, record-level:** every row has a label (clean or anomalous plus type). Metrics are precision, recall, F1, ROC-AUC, PR-AUC.
- **Track B, batch-level (drift):** data is cut into daily or weekly batches, with each batch labeled drifted or not. ML models get *batch summary statistics* as features, or you use a distribution test (KS, PSI) as an additional reference.

State this explicitly in the thesis. Otherwise a committee member will ask how a row-level model detects drift.

### Decision 3: Where anomalies are injected
- **Simple (recommended to start):** inject into the *central* integrated table, with a stable `_row_id`.
- **Realistic (upgrade later):** inject at the *source* level so the ETL propagates them (retry-caused duplicates, orphan foreign keys from missing customer rows). This matches your Section 2.3 narrative, but label lineage gets harder.

### Decision 4: How the rule baseline is built (fairness)
Reviewers will ask if you "tuned the rules to the injected anomalies". **Define the protocol now:** the expectation suite is derived from profiling the **clean** data and from generic data quality practice (nulls, ranges, uniqueness, referential checks), not from your injector configuration. Document it.

### Decision 5: Training regime for ML models
- Unsupervised, fit on data that is mostly clean but may contain some anomalies (realistic), or fit on clean data only (cleaner autoencoder assumption)?
- **Recommendation:** run both as a small ablation, since your Section 3.2.3 explicitly says contaminated training data hurts autoencoders.

### Decision 6: Split strategy
Split **by time** (train on earlier months, test on later), not randomly. It matches how monitoring works and is required for drift.

---

## 4. Phase 1: Environment and repository

### Project layout

```
dq-anomaly-thesis/
├── README.md
├── pyproject.toml            # or requirements.txt, pin versions
├── docs/
│   └── decisions.md
├── configs/
│   ├── injection_base.yaml
│   └── experiment_base.yaml
├── data/
│   ├── raw/                  # Olist CSVs (gitignored)
│   ├── interim/
│   └── dq.duckdb             # gitignored
├── src/dq/
│   ├── ingest.py             # CSV -> DuckDB source schemas
│   ├── etl.py                # sources -> central table
│   ├── clean.py              # build clean reference
│   ├── inject/               # one module per anomaly type
│   ├── rules/                # Great Expectations suite + stat rules
│   ├── features.py
│   ├── models/               # iforest.py, lof.py, autoencoder.py
│   └── evaluate.py
├── notebooks/
│   ├── 01_profiling.ipynb
│   └── 02_eda_after_etl.ipynb
└── tests/
    └── test_injectors.py     # injectors must be tested!
```

### Checklist
- [ ] Python 3.11 or 3.12 virtual environment
- [ ] Install: `duckdb pandas pyarrow scikit-learn pyod great-expectations torch pyyaml pytest jupyter kaggle`
- [ ] **Pin versions** in the lock file. Great Expectations changed its API significantly in its 1.x line, so check the current docs rather than older tutorials.
- [ ] Git repo with `data/` and `*.duckdb` in `.gitignore`
- [ ] A global `SEED` constant and a single place where random generators are created (`numpy.random.default_rng(seed)`)
- [ ] Log library versions into every results file (reproducibility section of the thesis)

---

## 5. Phase 2: Acquire and profile the dataset

### Download

```bash
# requires a Kaggle API token in ~/.kaggle/kaggle.json
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
```

(Or download manually from the Kaggle page and unzip into `data/raw/`.)

### Load into DuckDB for profiling

```python
import duckdb
con = duckdb.connect("data/dq.duckdb")

con.execute("CREATE SCHEMA IF NOT EXISTS raw")
for f in ["orders", "order_items", "customers", "order_payments",
          "products", "sellers", "product_category_name_translation"]:
    path = f"data/raw/olist_{f}_dataset.csv"   # check actual file names after unzip
    con.execute(f"CREATE OR REPLACE TABLE raw.{f} AS SELECT * FROM read_csv_auto('{path}')")
```

Check the real file names after unzipping, since a couple of them do not follow the pattern (the category translation file, for example).

### Profiling questions to answer (and put in the thesis)

For each table:
1. Row count, column types, date range
2. Null rate per column. Which nulls are **legitimate** (for example, no delivery date for cancelled orders)?
3. Key checks: are `order_id`, `customer_id`, `product_id` unique where they should be?
4. Referential integrity: do all `order_items.order_id` exist in `orders`? All `product_id` in `products`? All `seller_id` in `sellers`?
5. Distribution of numeric columns: price, freight_value, weight, dimensions. Look at skew. This decides whether z-score or IQR is sensible, and what a "natural outlier" is.
6. Cross-attribute sanity: delivered >= purchased? payment sum ~ price + freight per order?
7. Categorical cardinality: order_status values, payment_type values, number of categories

Example SQL:

```sql
-- null rate for each column of orders
SELECT
  COUNT(*) AS n,
  AVG((order_approved_at IS NULL)::INT) AS null_approved,
  AVG((order_delivered_customer_date IS NULL)::INT) AS null_delivered
FROM raw.orders;

-- orphan check
SELECT COUNT(*) FROM raw.order_items oi
LEFT JOIN raw.orders o USING (order_id)
WHERE o.order_id IS NULL;

-- legit nulls: delivered date vs status
SELECT order_status, COUNT(*), AVG((order_delivered_customer_date IS NULL)::INT)
FROM raw.orders GROUP BY 1 ORDER BY 2 DESC;
```

### Deliverable
`notebooks/01_profiling.ipynb` plus a short markdown list "natural quality issues found in the source data". This list becomes a short subsection in the thesis (dataset description) and justifies Phase 4.

---

## 6. Phase 3: Simulate the distributed pipeline

Goal: make the dataset *behave* like data from independent services feeding a central store, so the thesis claim "distributed data system" is defensible without a real cluster.

### Define four source services

| Service (DuckDB schema) | Owns | Source tables |
|---|---|---|
| `src_orders` | order lifecycle and line items | orders, order_items |
| `src_customers` | customer master data | customers |
| `src_catalog` | products and sellers | products, sellers, category translation |
| `src_payments` | payment transactions | order_payments |

Each schema gets its own copy of the tables, and ideally its own timestamp-based "extract" so you can emulate **batch loads** (for example, one extract per day or week, based on `order_purchase_timestamp`).

### Central store: the integrated table

Create `warehouse.fact_order_items` by joining the services. One row per order item is a good grain.

Suggested columns:
```
_row_id (surrogate key you generate, never changes)
order_id, order_item_id, customer_id, product_id, seller_id
order_status, purchase_ts, approved_ts, delivered_carrier_ts, delivered_customer_ts, estimated_delivery_ts
price, freight_value, payment_value, payment_type, payment_installments
product_category (translated), product_weight_g, product_length_cm, product_height_cm, product_width_cm
customer_state, seller_state
_batch_id (for example the purchase date or week)
_source_loaded_at
```

Notes:
- Aggregate payments per order *before* joining, otherwise multiple payment rows multiply your item rows.
- Keep `_row_id` and `_batch_id` from the start. Every later phase depends on them.
- Write ETL as SQL in DuckDB (`CREATE TABLE ... AS SELECT`), version-controlled in `etl.py`.

### Deliverable
- `etl.py` that rebuilds the central table from scratch in one command
- Row count reconciliation between sources and central table (include in thesis)
- A diagram of the simulated architecture (sources -> ETL -> central store -> checks) for the architecture chapter

---

## 7. Phases 4 and 5: Clean reference and anomaly injection

### Phase 4: Clean reference dataset

Purpose: a table you treat as "ground truth normal".

Steps:
1. Remove or repair the natural issues found in profiling (orphans, impossible dates, exact duplicates, clearly invalid values).
2. **Keep legitimate nulls** (cancelled orders without delivery dates). Removing them would make the data unrealistically clean, and they are a good test of false positives for the rule baseline.
3. Save as `warehouse.fact_order_items_clean` and never modify it again.
4. Record how many rows were removed or fixed and why. It is a thesis table.

Be honest in the text that "clean" means "cleaned as far as profiling can tell", and that natural residual anomalies may remain.

### Phase 5: Anomaly injection framework

#### Design principles
- **Input is always the clean table, output is a new table plus a label table.** The clean table is never edited.
- **Deterministic:** same config and seed give identical output.
- **Labels in a separate table:** `labels(_row_id, anomaly_type, subtype, injector, column)`. Joins are simple and the data table stays free of leakage (never leave an `is_anomaly` column in the features).
- **Configurable rate:** support 1%, 5% and 10% so you can show how performance depends on contamination.
- **Non-overlapping by default:** a row gets at most one anomaly, to keep per-type metrics interpretable (you can add a "mixed" experiment later).
- **Unit-test every injector** (it changes exactly the rows it says it changed, and only the intended columns).

#### Injector catalogue (mapped to your Section 2.2)

| Type | Subtypes to implement | Affected dimension |
|---|---|---|
| **Missing values** | MCAR (random), MAR (depends on another column, e.g. missing weight more likely for one category), MNAR (high prices more likely missing), plus **placeholders** (`-1`, `"N/A"`, `""`, `0`) | Completeness |
| **Duplicates** | exact duplicate rows; **near-duplicates** (same key, small typo or timestamp jitter); retry-style duplicates (same record re-sent in a later batch) | Uniqueness |
| **Schema / integrity violations** | negative or zero price; invalid `order_status`; malformed ID or timestamp (regex break); wrong type (text in a numeric column); **orphan foreign key**; delivered before purchased; payment inconsistent with price + freight | Validity, Consistency |
| **Statistical outliers** | point (price x 20 to x100); **contextual** (price plausible globally, wrong for category); **collective** (burst of abnormal orders in a short window) | Accuracy |
| **Drift** | sudden shift in mean price from batch T onwards; gradual shift; category mix change; change in a missing-value rate | Timeliness / distribution |

Tip: the contextual and collective outliers are what make the ML side interesting, because rules struggle there (your Section 3.1.4). Do not skip them.

#### Code skeleton

```python
# src/dq/inject/base.py
from dataclasses import dataclass
import numpy as np
import pandas as pd

@dataclass
class InjectionResult:
    df: pd.DataFrame          # modified data
    labels: pd.DataFrame      # _row_id, anomaly_type, subtype, column

def pick_rows(df, rate, rng, exclude=None):
    pool = df.index if exclude is None else df.index.difference(exclude)
    n = int(len(df) * rate)
    return rng.choice(pool, size=n, replace=False)

# src/dq/inject/missing.py
def inject_missing_mcar(df, cols, rate, rng, already_used=None):
    df = df.copy()
    idx = pick_rows(df, rate, rng, already_used)
    col_choice = rng.choice(cols, size=len(idx))
    for c in cols:
        rows = idx[col_choice == c]
        df.loc[rows, c] = np.nan
    labels = pd.DataFrame({
        "_row_id": df.loc[idx, "_row_id"].values,
        "anomaly_type": "missing",
        "subtype": "mcar",
        "column": col_choice,
    })
    return InjectionResult(df, labels), idx
```

Keep a running set of used row indexes so injectors do not overlap. Duplicates need special care: the duplicated copy needs a **new `_row_id`** and a label, and decide whether the original or the copy is "the anomaly" (usually the copy).

Injection config (YAML) example:

```yaml
seed: 42
total_rate: 0.05
mix:
  missing: 0.25
  duplicates: 0.15
  schema: 0.25
  outliers: 0.25
  # drift is applied at batch level, configured separately
drift:
  start_batch: "2018-03"
  type: sudden
  column: price
  factor: 1.4
```

#### Deliverables
- `inject/` modules plus unit tests
- A script `make_dataset.py --rate 0.05 --seed 1` producing `fact_order_items_dirty` and `labels`
- A summary table in the thesis: anomaly counts per type and subtype for each rate

---

## 8. Phases 6 to 11: Outline

### Phase 6: Rule-based baseline
- Build the expectation suite from the **clean** data profile (Decision 4):
  - completeness: `expect_column_values_to_not_be_null` for required columns
  - validity: ranges (`expect_column_values_to_be_between`), set membership for status and payment type, regex for IDs, type checks
  - uniqueness: `expect_compound_columns_to_be_unique` (or the equivalent in your installed version)
  - consistency: referential checks (via a join in DuckDB or pandas), delivered >= purchased
- Add z-score / modified z-score and IQR rules on price, freight and weight (your Section 3.1.2).
- Use Great Expectations with `result_format` set to return **all unexpected row indexes**, so you can convert the validation result into a record-level 0/1 prediction. Without that you cannot compute record-level precision and recall.
- Keep two variants: *deterministic rules only* and *deterministic plus statistical*. It makes a good ablation.
- A rule baseline produces binary output, so report precision, recall, F1 and show it as a single operating point on the ROC/PR plots rather than computing a ROC-AUC for it.

### Phase 7: ML detectors
- **Feature engineering** (the part that decides your results):
  - numeric columns, scaled (robust scaling is a good default given the skew)
  - categorical columns, encoded (one-hot for low cardinality, frequency or target-free encodings for high)
  - **null indicator features** for each column, so missing values are visible
  - derived features: `delivery_duration`, `freight / price`, `payment_value - (price + freight)`, `price / weight`
  - a **duplicate-count feature** (how many rows share the same key) if you want the ML track to have any chance on duplicates
- Be upfront that without such features the unsupervised models will score poorly on duplicates and schema violations. That is consistent with your Section 3.3 hypothesis and is a finding, not a bug.
- Models: `IsolationForest` (scikit-learn), `LOF` (PyOD or scikit-learn, with `novelty=True` if you want to train and test separately), autoencoder (PyTorch or PyOD's autoencoder, one bottleneck architecture, reconstruction error as score).
- Hyperparameters: small, documented grids (contamination, n_estimators, n_neighbors, bottleneck size). Do not tune on the test labels in a way you would not be able to in production. Preferably tune on a separate validation period.
- LOF is quadratic. For about 100k rows it is fine, but check memory and consider sampling during tuning.

### Phase 8: Experiments and evaluation
- Metrics: precision, recall, F1, ROC-AUC, **plus PR-AUC** (more informative under heavy class imbalance).
- Report **per anomaly type** (a recall table: rows = anomaly types, columns = methods). This table is the heart of your thesis and tests your Section 3.3 expectations directly (rules win on schema and duplicates, ML wins on contextual outliers and drift).
- Vary the injection rate (1%, 5%, 10%).
- Repeat across **at least 5 seeds** (different injections), report mean and standard deviation.
- Report runtime and memory per method (supports the scalability discussion on LOF vs Isolation Forest).
- Include the training-regime ablation from Decision 5.
- Add a short error analysis: which anomalies each method misses and why.
- Track B (drift): compare batch-level detection delay and detection rate, optionally against a classical test such as KS or PSI as an extra reference.

### Phase 9: BigQuery layer
- Load the central tables into a BigQuery dataset (the free sandbox is usually enough for this data size; check the current limits).
- Reproduce **at least one** representative check there: for example, rule checks written as SQL, or an aggregate-statistics query for drift per batch.
- Compare results against the DuckDB run to show equivalence, and report query time and cost-related observations.
- Be careful in the text about the claim: BigQuery is used to **represent the cloud warehouse layer**, not to prove distributed performance benefits. That keeps it defensible.

### Phase 10: Writing
- Write results as you generate them. Do not leave all writing until the end.
- Chapters you will need beyond theory: dataset and architecture, injection methodology, experimental setup, results, discussion (including threats to validity: synthetic anomalies, single domain, one dataset, simulated distribution), conclusion and future work.
- Threats to validity to state openly: injected anomalies are only a proxy for real failures; results come from one dataset; "distributed" is simulated.

### Phase 11: Optional tool packaging
- Wrap the best-performing combination (rules + one ML detector) in a small CLI: `dqmon scan table.parquet --config rules.yaml`.
- Keep it clearly separate from the thesis claims, and check the dataset license before demoing it publicly.

---

## 9. First week plan (concrete)

| Day | Task |
|-----|------|
| 1 | Write `docs/decisions.md` (Decisions 1-6), raise the autoencoder amendment with your supervisor |
| 2 | Set up repo, environment, version pinning, `.gitignore`, seed utility |
| 3 | Download Olist, load into DuckDB, run row counts and null rates |
| 4 | Referential integrity, key uniqueness and date sanity checks, begin the "natural issues" list |
| 5 | Distribution plots for price, freight, weight; finish profiling notebook |
| 6-7 | Draft the four source schemas and sketch the central-table SQL |

---

## 10. Risks and how to handle them

| Risk | Mitigation |
|---|---|
| Natural anomalies contaminate ground truth | Phase 4 cleaning and an honest limitation note |
| Rule baseline looks "too easy" or "unfair" | Decision 4 protocol, write rules before looking at injector configs |
| ML models fail on duplicates and schema errors | Expected; engineer null/duplicate features, report the finding rather than hiding it |
| Autoencoder tuning eats time | One architecture, small grid, fixed budget (for example, 3 days) |
| LOF too slow | Sample for tuning, use PyOD, cap n_neighbors grid |
| GX API differences between tutorials | Pin version, follow the docs for that version, wrap GX in one module so the rest of the code does not depend on it |
| Scope creep (startup tool, streaming, more datasets) | Keep Phase 11 optional and gated on Phases 0-10 being done |
