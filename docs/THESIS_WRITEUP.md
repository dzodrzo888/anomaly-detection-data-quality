# Practical part: what was built, why, and what came out

A complete account of the practical work, ordered by the thesis outline so each section can be filled from here.
Every number below comes from files in `results/` (tables in `results/tables/`, figures in `results/figures/`,
raw metrics in `results/track_a/`, `results/track_b/`, `results/bigquery/`). Design decisions are numbered D1-D10 as in
`docs/decisions.md`; findings are numbered F1-F16 as in `docs/PROGRESS.md`.

**Review extensions (2026-10-09):** after an external review, the comparison was stress-tested for fairness
(held-out anomaly types, a domain-free feature set, a stronger rule baseline, real anomalies, tuning without the
test period, scale). Results are in **section 10**; they qualify several claims below, and the limitations and
threats (8.3, 8.4) were updated. The original numbers in sections 7-9 are unchanged and still reproduce exactly.

**Where the build differs from the outline's assumptions** (worth knowing before writing):

| Outline says | What was actually done | Why |
|---|---|---|
| Three-way comparison: rules vs IF vs LOF; autoencoder optional | Four-way: rules vs IF vs LOF vs autoencoder | Autoencoders confirmed in the assignment (D1) |
| Metrics: precision, recall, F1, ROC-AUC | + PR-AUC and recall *per anomaly subtype* | Classes are highly imbalanced (1-10 %); ROC-AUC looks optimistic there |
| `is_anomaly` + `anomaly_type` column in the data | Separate label table keyed by `_row_id` | A label column inside the data risks leaking into features |
| "Contamination parameter for IF and LOF" | Threshold = 95th percentile of *training* scores | The true contamination is unknown in production (D8) |
| LOF better than IF on contextual anomalies (3.2.2 hypothesis) | Confirmed: LOF 0.62, **autoencoder 0.59**, IF 0.03 | Local density (LOF) and reconstruction of the joint pattern (autoencoder) both see context; IF's random single-feature splits do not |
| ML expected to win on drift | It does not, at usable thresholds (F14). The autoencoder *reacts* most to drift, but its alarms are dominated by natural drift | Natural drift in the real data dominates; see 7.4 |
| A single "rules OR ML" hybrid is optimal | The plain OR lowers F1 even with the best ML partner, the **autoencoder** (chosen over LOF); a two-tier design works (F16) | See 8.2 |
| BigQuery "upload" as a pipeline step | BigQuery used to verify portability and measure runtime of the same checks | Avoided storing credentials locally; see 6.6 |

---

## 1. Introduction - inputs from the practical part

- **Concrete scenario for 1.1** (real, from this build): a payments service and an orders service disagree. The
  integrated table then contains orders whose payment total no longer equals items + freight. In the Olist source
  data this already happens naturally in 249 orders (vouchers, partial payments), and retries produce duplicates that
  land in a later weekly batch. Both are exactly the kind of cross-service errors that go unnoticed downstream.
- **Gap for 1.2** (supported by the results): rules are excellent on what can be specified (≈100 % recall on schema
  violations, F12) and blind to contextual/collective outliers (0 %). ML catches part of the latter (LOF 63 %, autoencoder 59 % of
  contextual outliers; Isolation Forest only 3 %) but at much lower precision. How these trade off on realistic e-commerce data in a
  multi-service setting is what the practical part answers.

## 2-4. Theory chapters - which parts the practical work actually exercises

- **2.1 scoping sentence:** the injected anomalies and the rules cover **completeness, validity, uniqueness and
  consistency** directly; **accuracy** via statistical outliers; **timeliness** via the freshness rule (10.9).
  Drift (Track B) is a change of the data distribution over time, not a timeliness defect; present it as a
  temporal property that cuts across dimensions (see `docs/REVIEW_2026-10-14.md`).
  Every injected subtype and every rule is tagged with its dimension in the code.
- **2.2 taxonomy -> implementation** (one injector per concept; full catalogue in 5.4.1):
  missing values with Rubin's MCAR/MAR/MNAR plus disguised placeholders; duplicates (exact, near, retry, rekeyed);
  integrity violations covering key, inclusion and functional dependencies (Batini & Scannapieco); outliers following
  Chandola et al.'s point/contextual/collective split; data drift (input distribution only, no target, so it is data
  drift, not concept drift).
- **3.2.1/3.2.2 testable hypothesis** from the outline ("LOF better than IF on contextual anomalies"): **confirmed**,
  LOF 0.62 vs IF 0.03 recall on contextual outliers (F12). The **autoencoder** (3.2.3) is close to LOF (0.59), which
  supports the 3.2.3 claim that reconstruction models capture relationships between attributes that single-feature
  splits miss.
- **3.2.3 claim that anomalies in the training data hurt autoencoders:** **confirmed** and quantified. PR-AUC falls
  from 0.61 to 0.52, and contextual-outlier recall from 0.59 to 0.12 (F9).
- **4.4 bridge:** the evaluated setting is **batch validation at rest** (weekly batches in the warehouse). Record-level
  rules could also run on load; the ML detectors and all drift checks need a representative history, so they run at
  rest. The SQL portability result (F15) supports pushing rule checks into the warehouse.

---

## 5. Methodology

### 5.1 Research design overview
- **Comparison:** a rule-based baseline (Great Expectations, with an optional statistical-rule extension) against
  three unsupervised detectors from three paradigms: Isolation Forest (isolation-based), LOF (density-based) and an
  autoencoder (reconstruction-based). All are evaluated on the same labeled data.
- **Two evaluation tracks** (D2), because the five anomaly types live at different levels:
  - **Track A, record level:** missing values, duplicates, schema/integrity violations, outliers. Every row is
    labeled.
  - **Track B, batch level:** drift. A weekly batch is labeled drifted or not. A single row cannot "be drift", so
    this is evaluated per batch.
- **Why this set of methods is defensible:** the rules anchor the comparison to current industry practice; the three
  ML paradigms are exactly the taxonomy of Section 3.2, so the comparison has breadth without being a benchmark of
  everything.

### 5.2 Dataset description
- **Source:** Olist Brazilian E-Commerce Public Dataset (Kaggle, licence CC BY-NC-SA 4.0): about 100k real orders
  from 2016-2018, delivered as 9 relational tables. Seven are used: orders, order_items, customers, order_payments,
  products, sellers, category translation.
- **Why Olist and not a synthetic set:** it is real, so it has realistic skew, seasonality and categorical structure,
  and it is multi-table. The tables map naturally onto independent services, and it supports every constraint type
  of Section 2.2.3: keys, foreign keys, product → category functional dependency, and cross-attribute rules.
- **Grain of the analysis:** one row per order item. Central table: 112,650 rows. Study window: 2017-01 to 2018-08,
  87 weekly batches.
- **Real-world characteristics worth reporting** (`docs/natural_issues.md`, `notebooks/01_profiling.ipynb`):
  - Price is heavily right-skewed: median 75 BRL, 99th percentile 890, maximum 6,735. Freight skewness is 5.6.
    This decides how the statistical rules behave.
  - Volume grows strongly through 2017.
  - 2018 shows real drift:
    - delivery times fall from about 13 to about 8 days;
    - the Brazilian truckers' strike in late May 2018 cuts volume and spikes prices;
    - freight levels change;
    - the debit-card share and the category mix shift.
  - Legitimate nulls: orders never delivered have no delivery date (2.1 % of rows).
- **Natural quality issues found by profiling and removed to build the clean reference** (thesis table
  `results/tables/clean_removals.md`). 2,499 rows (2.2 %) were removed, leaving **110,151 rows**:

  | Issue | Rows removed |
  |---|---:|
  | Product without a category | 1,601 |
  | Outside the study window | 371 |
  | Payment ≠ items + freight by more than 1 BRL | 263 |
  | Impossible timestamp order | 229 |
  | "Delivered" status without a delivery date | 23 |
  | Missing or zero product attributes | 9 |
  | Invalid payment attributes | 3 |

  Legitimate nulls were kept on purpose: they test the false-positive behaviour of the rules.
  "Clean" means clean as far as profiling can tell.

### 5.3 Simulating a distributed pipeline
- **Four source services** as separate DuckDB schemas (`src/dq/ingest.py`):

  | Service | Owns |
  |---|---|
  | `src_orders` | orders and line items |
  | `src_customers` | customer master data |
  | `src_catalog` | products, sellers, category names |
  | `src_payments` | payment transactions |

  Each table carries an emulated weekly extract stamp.
- **Central store:** `warehouse.fact_order_items`, built by SQL ETL (`sql/duckdb/etl_fact_order_items.sql`):
  - Payments are aggregated per order *before* the join; otherwise multiple payment rows would multiply item rows.
  - Every row gets a stable surrogate key `_row_id`, a weekly `_batch_id` and a `_source_loaded_at` load timestamp.
- **Landing table stores IDs and timestamps as text** (D7), as services deliver JSON/CSV. This makes format and type
  violations observable and validates them downstream, which is realistic.
- **Reconciliation** (`results/tables/reconciliation.md`): the 112,650 source items equal the 112,650 central rows.
- **Honesty statement for the text:** this is a *simulated* multi-service pipeline on one machine, not a multi-node
  deployment. That is common and reasonable at thesis scale because the anomalies of interest come from integration
  between services, not from the number of nodes. Cloud-warehouse behaviour is represented by BigQuery (7.5).

### 5.4.1 Anomaly types injected
Injection framework: `src/dq/inject/`, configs in `configs/injection_base.yaml` and `configs/drift_scenarios.yaml`.

**Principles:**
- The input is always the frozen clean table; the output is a modified copy plus a separate label table.
- Deterministic: the same config and seed give identical output (unit-tested).
- At most one anomaly per row (D10), so per-type recall is interpretable.
- Rates of 1 %, 5 % and 10 % of rows. Mix: missing 25 %, duplicates 15 %, schema 30 %, outliers 30 %, split evenly
  across subtypes.
- 31 unit tests check that each injector changes exactly the rows it labels, and only the labeled column.

| Type (dimension) | Subtype | Exactly how it is injected |
|---|---|---|
| Missing (completeness) | MCAR | Random rows; one of 8 required columns set to NULL |
| | MAR | `product_weight_g` set to NULL, 20× more likely for 3 randomly chosen categories (depends on an observed column) |
| | MNAR | `price` set to NULL with probability ∝ (price rank)² (depends on the missing value itself) |
| | placeholder | Disguised missing values: −1 / 0 in numeric columns, "N/A" / "" in text columns |
| Duplicate (uniqueness) | exact | Row copied with a new `_row_id`, same batch |
| | near | Copy with a ±1-120 s timestamp jitter and a ±0.01 freight change (re-serialisation by another service) |
| | retry | Copy re-sent 1-3 weekly batches later (retry mechanism, Section 2.3) |
| | rekeyed | Copy with a new `order_item_id` (a retry that created a new line item); the key differs, the content is identical |
| Schema/integrity (validity, consistency) | negative_price | Price negated, or set to 0 (20 %) |
| | invalid_status | Status outside the allowed set ("DELIVERED", "deliverd", "unknown", …) |
| | malformed_id | ID truncated, upper-cased, prefixed or with a separator inserted |
| | malformed_timestamp | US date format, epoch number, ISO-T format or free text in a text timestamp |
| | orphan_fk | Well-formed but non-existent customer, product or seller ID (inclusion dependency) |
| | fd_violation | Category changed while `product_id` stays (functional dependency product → category) |
| | delivered_before_purchase | Delivery date set 1-30 days before purchase (cross-attribute rule) |
| | payment_mismatch | Payment total × or ÷ 1.3-2.5, no longer equal to items + freight |
| Outlier (accuracy) | point | Price × 20-100, freight × 20-50 or weight × 20-50 |
| | contextual | Price set to 5-10× its *category* median but capped at 260 BRL, below every global outlier threshold |
| | collective | Bursts of 25 consecutive orders (same week, same seller state) with freight × 1.8-2.6; each value alone is plausible |
| Drift (distribution over time, Track B) | sudden | Price × 1.10 / 1.25 / 1.50, or freight × 1.25, from week 18 of 2018 onwards |
| | gradual | Price factor ramps from 1.0 to 1.5 over 12 weeks |
| | category mix | 50 % of rows of the 3 largest categories dropped from drifted weeks |
| | missing rate | Null rate of the (legitimately nullable) delivery date raised by 5 % or 15 % |

Rows per type at 5 % (thesis table `results/tables/injection_summary_r0.05.md`): about 206 per schema/duplicate
subtype, 344 per missing subtype and 550 per outlier subtype, out of 110,977 rows.

### 5.4.2 Ground truth labeling
- Labels live in a separate table, `labels(_row_id, anomaly_type, subtype, column)`, joined only at evaluation. The
  data the detectors see never contains a label column, so labels cannot leak into features.
- Duplicate copies get a fresh `_row_id`. The **copy** is the anomaly and the original stays clean (D9).
- Track B labels are per batch: drifted from the start week onwards, with an "intensity" for gradual drift.

### 5.5 Tools and technologies (what each does *in this pipeline*)
- **DuckDB 1.5:**
  - hosts the four source services and the central and clean tables;
  - runs ingest, ETL, cleaning and profiling;
  - provides the reference sets (master data) for the referential checks;
  - runs the generated rule SQL (7.5).
- **BigQuery:** the cloud warehouse layer. The same rule checks and drift metrics, generated as GoogleSQL, are run
  there to show portability and to measure runtime.
- **Great Expectations 1.23:**
  - implements the rule baseline (68 expectations);
  - row-level predictions come from `result_format=COMPLETE` with `_row_id` as the index column, which is what makes
    record-level precision and recall possible;
  - also runs batch-level rules on a weekly metrics table in Track B.
- **scikit-learn 1.9:** Isolation Forest, LOF and all metrics.
- **PyTorch 2.14:** the autoencoder.
- **pandas, NumPy, SciPy:** feature engineering, KS tests.
- Exact versions are written into every `results/*/run_info.json`.

### 5.6 Evaluation metrics
- **Precision, recall, F1** at the operating threshold. Recall matters because missed anomalies propagate
  downstream; precision matters because false alarms erode trust in monitoring.
- **ROC-AUC and PR-AUC:** threshold-free, for methods that output scores. PR-AUC is emphasised because anomalies are
  1-10 % of rows, where ROC-AUC is optimistic: with a large majority of negatives, the false-positive rate stays low
  even when false positives outnumber true positives.
- **Recall per anomaly subtype** is the central table: it shows *which* method catches *which* problem. Precision per
  type is undefined, because false positives have no type.
- **Oracle best-F1** is the best F1 over all thresholds, reported only as an upper bound.
- **Rules are binary:** they give one operating point and no AUC.
- **Track B uses a paired design:**
  - Each drift scenario is compared with a no-drift control over the same weeks.
  - *False-alarm rate:* alarms on the control.
  - *Attributable detection rate:* drifted weeks that alarm while the control does not.
  - *Paired AUC:* the share of drifted weeks whose score the injected drift increased; 0.5 means no reaction.
  - *Detection delay:* weeks from drift onset to the first attributable alarm.

### 5.7 Experimental setup
- **Time-based split (D6):**
  - Train: 2017, 49,755 rows, 52 weeks.
  - Test: 2018-01 to 2018-08, about 60,400 rows, 35 weeks.
  - This matches monitoring practice (fit on the past, check the present) and is required for drift. The split uses
    `_batch_id`, never the possibly malformed purchase timestamp.
- **Rules are learned from the clean 2017 profile only (D4)**, never from the injection config:
  - required columns are those never null in clean training data;
  - allowed values are the sets observed in training;
  - statistical bounds are computed from training data.
  - This keeps the baseline fair. Caveat for the text: the same author wrote both the injector and the rules.
- **Training regimes for the ML models (D5, extended):**
  - *clean:* fit on clean 2017;
  - *contaminated:* fit on injected 2017, the realistic case;
  - *transductive:* fit on the scanned 2018 data itself, the classical unsupervised use. The threshold is then the
    95th percentile of the test scores themselves, so the flag rate equals 5 % by construction; at the 5 % rate
    precision ≈ recall for every transductive model. State this when reporting those rows.
- **Features (`src/dq/features.py`), 58 in total:**
  - log-transformed amounts, weights and dimensions;
  - durations between lifecycle timestamps;
  - derived ratios: freight/price, payment − (items + freight), price per kg, price vs category median;
  - frequency-encoded categoricals;
  - null and bad-parse indicators for every column;
  - optional "structural" flags: key duplicate, ID format, product → category mismatch.
  - Scaling: continuous features are robust-scaled; binary flags are standardised with a variance floor, so a flag
    never seen in training still gets a large value. Everything is clipped to ±50.
- **Thresholds (D8):** flag when the score exceeds the 95th percentile of the scores on the training data, which a
  practitioner can set without labels.
- **Hyperparameters:**
  - *default* = literature values: IF with 100 trees and ψ = 256 (Liu et al.), LOF with k = 20 (Breunig et al.),
    autoencoder d-64-8-64-d.
  - *tuned* = small grids selected by PR-AUC on an **independent injection (seed 0)**, never on the evaluation seeds:
    IF ψ ∈ {256, 2048, 8192} and trees ∈ {100, 300}; LOF k ∈ {10, 20, 50, 100}; autoencoder bottleneck ∈ {4, 8, 16}
    and hidden ∈ {32, 64}.
  - Chosen values are in `configs/tuned_params.yaml`; the full sensitivity grid is in
    `results/tables/tuning_grid.csv`.
- **Track B (drift) setup:**
  - Reference: 45 clean 2017 weeks with at least 500 rows; monitored: 34 weeks of 2018 (truncated last week dropped);
    drift starts at week 18, leaving 17 clean weeks for false alarms.
  - Each week is summarised into about 60 statistics: log-amount moments, null fractions, category, payment and
    state shares, mean delivery days.
  - Detectors: GX batch rules on the weekly metrics table; KS + PSI tests; and IF (200 trees), LOF (k = 5) and an
    **autoencoder** on the standardised weekly vectors. The autoencoder is deliberately tiny (d-16-4-16-d, batch 8,
    up to 300 epochs, early-stopping patience 20 on a 20 % validation slice) because it trains on only 45 vectors.
  - Two reference modes: fixed (2017) and rolling (previous 8 weeks; rules and ML then work on deviations from the
    trailing 8-week mean).
- **Repetitions:** 3 rates × 5 seeds (different injections). Results are reported as mean ± sd; sd is at most 0.03
  for all headline numbers.
- **Reproducibility:**
  - one seed constant and a single generator factory (`dq.config.rng`);
  - pinned `requirements.txt`;
  - frozen Parquet snapshot of the clean reference;
  - configs in git;
  - library versions written into every results file;
  - all steps re-runnable via scripts (README "Quick start").

---

## 6. Implementation

### 6.1 Data pipeline construction
Data flow:
1. Raw Olist CSVs.
2. Four DuckDB source-service schemas.
3. SQL ETL into the central landing table.
4. Profiling and cleaning into the frozen clean reference (also saved as Parquet).
5. Labeled injection: dirty table plus label table.
6. Detectors: GX rules and ML models in Track A; batch detectors in Track B.
7. Evaluation, producing tables and figures.

In parallel, the same rules are generated as SQL and run in DuckDB and BigQuery. The README holds an ASCII
version of this pipeline diagram to redraw as the figure for 6.1.

| Step | Code |
|---|---|
| Ingest | `src/dq/ingest.py` |
| ETL + clean reference | `src/dq/etl.py`, `sql/duckdb/*.sql` |
| Injection | `src/dq/inject/`, `scripts/make_dataset.py` |
| Rules | `src/dq/rules/` |
| Features + models | `src/dq/features.py`, `src/dq/models/` |
| Experiments | `scripts/tune.py`, `scripts/run_track_a.py`, `scripts/run_track_b.py`, `scripts/eval_hybrid.py` |
| Report | `scripts/make_report.py` |
| BigQuery | `src/dq/rules/sql_rules.py`, `scripts/bigquery_bundle.py` |

### 6.2 Rule-based baseline implementation
68 expectations in `src/dq/rules/gx_suite.py`. Mapping to anomaly types (which rule caught what, measured:
`results/tables/a7_rule_hits.md`):

| Dimension | Expectations | Targets |
|---|---|---|
| Completeness | `ExpectColumnValuesToNotBeNull` for each required column; conditional not-null for the delivery date of delivered orders (`row_condition`) | missing values |
| Validity | `ExpectColumnValuesToMatchRegex` (32-hex IDs, `YYYY-MM-DD HH:MM:SS` timestamps); `ExpectColumnValuesToBeInSet` (status, payment type, category, states); `ExpectColumnValuesToBeBetween` (price > 0, freight ≥ 0, weight > 0, installments 1-24, …) | malformed values, placeholders, negative prices |
| Uniqueness | `ExpectCompoundColumnsToBeUnique(order_id, order_item_id)`, post-processed to flag all but the first-loaded row (D9) | duplicates |
| Consistency | `ExpectColumnValuesToBeInSet` against master data (foreign keys); `ExpectColumnPairValuesToBeEqual` against the catalog category (functional dependency); `ExpectColumnPairValuesAToBeGreaterThanB` on parsed timestamps; payment − items within ±1 BRL | orphans, FD violations, impossible dates, payment mismatch |
| Statistical (optional) | `ExpectColumnValuesToBeBetween` with bounds from z-score \|z\| > 3, modified z-score > 3.5 (median/MAD) or Tukey IQR 1.5 on price, freight, payment, weight | point outliers |

**Four variants (ablation):**
- deterministic only (`rules_det`);
- deterministic + z-score;
- deterministic + modified z-score;
- deterministic + IQR.

### 6.3-6.4 Isolation Forest and LOF implementation
- **Isolation Forest:** `sklearn.ensemble.IsolationForest(n_estimators, max_samples=ψ)`. Score =
  `-score_samples(X)`, i.e. Liu et al.'s s(x, ψ) in [0, 1].
- **LOF:**
  - `sklearn.neighbors.LocalOutlierFactor(n_neighbors=k, novelty=True)`, fit on the training regime and scoring the
    test rows; score = the LOF value.
  - In the transductive regime, classical in-sample LOF is used (`novelty=False`, `negative_outlier_factor_`).
- **Scores to binary flags:** score > the 95th percentile of the training scores. Binary flags feed
  precision/recall/F1; raw scores feed ROC-AUC and PR-AUC.
- **LOF training scores (D17):** for LOF the training-score reference is the in-sample LOF of the fit
  (`negative_outlier_factor_`), not `score_samples` on the training rows: in novelty mode a training row would be
  its own nearest neighbour, which biases its LOF low and the threshold with it (10.8).

### 6.5 Autoencoder
- PyTorch MLP d → hidden → bottleneck → hidden → d with ReLU, MSE loss, Adam (learning rate 1e-3), batch size 512,
  up to 40 epochs.
- Early stopping on a 10 % validation slice with patience 5.
- Score = per-row mean squared reconstruction error. One fixed architecture with a small grid (bottleneck, hidden
  width), to cap tuning time.

### 6.6 Practical challenges and design decisions (the build notes)
1. **Stale value sets.** The rule `in_set:seller_state`, learned from 2017, raised 404 false positives in 2018:
   sellers from states never seen before. The rule was not patched, because it is the thesis's Section 3.1.4 argument
   (Redyuk et al.) observed in real data (F2).
2. **Statistical rules on skewed data.** Modified z-score and IQR each flag 4-8k clean rows per column; precision
   collapses to 0.15 (F3). This is a practical demonstration of why the IQR/z-score discussion in 3.1.2 matters.
3. **GX quirks (version 1.x API):**
   - compound-uniqueness flags *every* row of a duplicate group, so it was post-processed to keep the first-loaded row;
   - `ExpectCompoundColumnsToBeUnique` requires at least two columns;
   - GX runs on pydantic v1 models.
   - GX is wrapped in one module so the rest of the code does not depend on its API.
4. **Isolation Forest with ψ = 256 underperforms.** ROC-AUC is only 0.62-0.72. With 19 rare, heterogeneous anomaly
   subtypes (each about 0.2 % of rows), a 256-row subsample rarely contains any of them, so trees seldom split on the
   relevant feature. ψ = 8192 lifts ROC-AUC to 0.85 (F5).
5. **Clean-trained IF is blind to never-seen flags.** Indicator features that are constant in clean training data are
   never used for splits, so IF *needs* contaminated or transductive training (F9).
6. **In-sample LOF is masked by duplicates.** Exact duplicates are each other's nearest neighbours (distance 0), so
   transductive LOF falls to ROC-AUC 0.55 (F6).
7. **LOF cost.** At k = 50-100, neighbour search over about 50k × 58 features dominated the experiment runtime
   (roughly 3 hours for the full grid). The memory peak grows with k (117-236 MB vs 87 MB).
8. **Natural drift broke the naive drift evaluation.** With 2017 as a fixed reference, 82-94 % of *clean* 2018 weeks
   raised alarms. This led to two changes:
   - a rolling 8-week reference;
   - the paired no-drift-control evaluation (F7).
9. **KS tests at large sample sizes.** With about 40k reference rows every week differs "significantly", so an
   effect-size floor (KS D > 0.1) was required (F8). Batch rules over about 60 metrics also needed calibrating
   (multiple comparisons): k was set so that 5 % of reference weeks raise an alarm.
10. **DuckDB vs BigQuery SQL dialect differences** (F15):
    - `GREATEST` ignores NULLs in DuckDB but returns NULL in BigQuery;
    - datetime differences need `DATETIME_DIFF` in BigQuery vs `date_diff` in DuckDB;
    - regex functions differ (`REGEXP_CONTAINS` vs `regexp_full_match`);
    - safe timestamp parsing differs (`SAFE.PARSE_DATETIME` vs `try_strptime`).
    Solved by generating both dialects from one rule profile.
11. **Credentials.** To avoid storing Google credentials locally, BigQuery was run manually in the web console from a
    generated bundle (data + SQL); the results were compared automatically afterwards. A reasonable security practice
    worth one sentence.
12. **Autoencoder design and tuning.**
    - One fixed architecture with a small grid and early stopping, to cap tuning time (the roadmap's risk list).
    - Unbounded inputs blow up reconstruction errors (e.g. a price × 100), so all features are clipped to ±50.
    - Tuning by overall PR-AUC changed *what* it catches: the selected configuration (bottleneck 16, hidden 32) catches
      more contextual outliers than the default (bottleneck 8, hidden 64: 0.59 vs 0.36) but fewer collective ones (0.11
      vs 0.30). A single tuning metric hides such per-type trade-offs.
    - In Track B the autoencoder trains on only 45 weekly vectors; a tiny network with long training and strong early
      stopping was needed for stable scores.
13. **Threshold selection.** Unsupervised scores need a threshold without labels. The percentile of training scores
    (D8) was used; F1 depends strongly on it (F16), which is why AUC metrics are reported as well.

---

## 7. Results and evaluation

**Figures to use:**
- `results/figures/a2_recall_by_subtype.png`: the key figure.
- `results/figures/a3_f1_by_rate.png`
- `results/figures/a4_training_regime.png`
- `results/figures/b2_paired_auc_rolling.png` (and `…_fixed.png`)

**Tables to use:**
- `results/tables/a1-a8`, `b1-b2`.

### 7.1-7.3 (and 7.6) Per-method results
**Overall at 5 % contamination, mean of 5 seeds** (`a1_main_comparison.md`; representative configuration per method):

| Method | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|
| Rules, deterministic | 0.826 | 0.642 | **0.722** | – | – |
| Rules + z-score | 0.403 | 0.748 | 0.524 | – | – |
| Rules + modified z-score | 0.150 | 0.835 | 0.254 | – | – |
| Rules + IQR | 0.146 | 0.846 | 0.249 | – | – |
| Autoencoder (tuned, clean training) | 0.384 | 0.708 | 0.498 | 0.884 | **0.612** |
| LOF (tuned, clean training) | 0.285 | 0.762 | 0.414 | **0.894** | 0.595 |
| Isolation Forest (tuned, transductive) | 0.396 | 0.393 | 0.394 | 0.838 | 0.264 |
| Isolation Forest (default ψ = 256, clean) | 0.099 | 0.094 | 0.097 | 0.620 | 0.077 |

**Recall per anomaly subtype at 5 %** (`a2_recall_by_subtype.md`, the central result):

| Subtype | Rules (det.) | Rules + modified z | Autoencoder | Isolation Forest | LOF |
|---|---:|---:|---:|---:|---:|
| duplicate: exact / near / retry | 1.00 / 1.00 / 0.95 | 1.00 / 1.00 / 0.96 | 1.00 / 1.00 / 0.95 | 0.28 / 0.30 / 0.26 | 1.00 / 1.00 / 0.95 |
| duplicate: rekeyed | 0.01 | 0.24 | 0.06 | 0.02 | 0.07 |
| missing: MCAR / MAR / MNAR | 1.00 | 1.00 | 1.00 | 0.57-0.70 | 1.00 |
| missing: placeholder | 0.91 | 0.92 | 0.60 | 0.28 | 0.53 |
| schema: format / status / negative price | 1.00 | 1.00 | 0.99-1.00 | 0.40-0.86 | 0.97-1.00 |
| schema: orphan FK | 1.00 | 1.00 | 0.05 | 0.03 | 0.10 |
| schema: FD violation | 1.00 | 1.00 | 0.52 | 0.36 | 0.56 |
| schema: delivered before purchase | 1.00 | 1.00 | 0.60 | 0.02 | 0.94 |
| schema: payment mismatch | 1.00 | 1.00 | 1.00 | 0.16 | 1.00 |
| outlier: point | 0.01 | 0.98 | 0.75 | 0.35 | 0.90 |
| outlier: contextual | 0.00 | 0.10 | 0.59 | 0.03 | **0.62** |
| outlier: collective | 0.00 | **0.71** | 0.11 | 0.04 | 0.36 |

**Effect of the contamination rate** (`a3_by_rate.md`; F1 at 1 / 5 / 10 %):

| Method | 1 % | 5 % | 10 % |
|---|---:|---:|---:|
| Rules (det.) | 0.55 | 0.72 | 0.76 |
| Autoencoder | 0.20 | 0.50 | 0.62 |
| LOF | 0.14 | 0.41 | 0.56 |
| Isolation Forest | 0.17 | 0.39 | 0.37 |

- Recall is almost constant across rates; the F1 drop at 1 % is a precision (base-rate) effect.
- PR-AUC of the autoencoder and LOF stays at about 0.52-0.66: their ranking quality does not depend on
  contamination when trained on clean data.

**Training regime** (`a4_training_regime.md`; PR-AUC, tuned, 5 %):

| Model | clean | contaminated | transductive |
|---|---:|---:|---:|
| Isolation Forest | 0.11 | 0.27 | 0.26 |
| LOF | 0.59 | 0.36 | 0.30 |
| Autoencoder | 0.61 | 0.52 | 0.51 |

The aggregate hides how much contamination costs on the anomalies ML is needed for. Contextual-outlier recall, tuned,
5 %:

| Model | clean | contaminated | transductive |
|---|---:|---:|---:|
| Isolation Forest | 0.05 | 0.03 | 0.03 |
| LOF | 0.62 | 0.28 | 0.13 |
| Autoencoder | 0.59 | 0.12 | 0.22 |

**Feature ablation** (`a5_feature_ablation.md`; PR-AUC, default hyperparameters, clean training):
- Structural features help the autoencoder (0.54 → 0.61) and LOF (0.56 → 0.59) modestly.
- The ML models detect most anomalies from attribute features alone. The structural features mainly help on
  duplicates and ID format.

**Drift, Track B** (`b1_false_alarms.md`, `b2_drift_detection.md`, 5 seeds):

| Reference | False-alarm rate on the no-drift control |
|---|---|
| fixed (2017) | rules 0.88, KS/PSI tests 0.94, LOF 0.82, autoencoder 0.89, IF 0.30 |
| rolling (8 weeks) | rules 0.56, tests 0.27, LOF 0.41, autoencoder 0.51, IF 0.07 |

- **Reaction (paired AUC, rolling reference):**
  - the autoencoder reacts most (0.72-0.91 across scenarios), then LOF (0.65-0.84) and IF (0.56-0.88);
  - KS/PSI tests reach 0.50-0.76;
  - GX batch rules reach 0.50-0.72 and do not react to 10-25 % price shifts (0.50-0.53).
- **Usable alarms (attributable detection, rolling):**
  - KS/PSI tests are best: 41 % of drifted weeks for +25 % freight, 24 % for +50 % price, 0-18 % for the others;
  - ML at most 15 % (IF on +50 % price; LOF up to 12 %, autoencoder up to 5 %), GX batch rules 0-8 %;
  - +5 % missing delivery dates is practically undetected (≤ 7 % for every method).

### 7.4 Comparative analysis (the core contribution)
- **Rules win where a condition can be written:**
  - schema and integrity violations (100 %);
  - missing values (≈100 %, 91 % for placeholders);
  - key-based duplicates (95-100 %).
  - They also win the overall F1 (0.72) at every rate, with by far the best precision (0.83 at 5 %, 0.91 at 10 %).
- **ML wins where no single-column rule exists:**
  - contextual outliers: LOF 0.62, autoencoder 0.59, rules 0.00;
  - collective outliers: LOF 0.36 vs 0.00 for the deterministic rules. The statistical rules do better (0.71) only
    because the burst inflates freight beyond the global bounds.
- **Nobody catches information-free anomalies:**
  - rekeyed duplicates (max 0.25 across all configurations);
  - orphan foreign keys for ML (0.05-0.10). A well-formed but non-existent ID carries no statistical signal; only a
    lookup against master data finds it.
- **Between the ML methods:**
  - LOF > autoencoder on contextual (0.62 vs 0.59) and collective (0.36 vs 0.11) outliers, and on point outliers
    (0.90 vs 0.75);
  - autoencoder > LOF on overall precision (0.38 vs 0.29), F1 (0.50 vs 0.41) and PR-AUC (0.61 vs 0.60), and it is
    cheaper to score (no neighbour search);
  - both lose most of their contextual-outlier recall when trained on contaminated data (autoencoder 0.59 → 0.12,
    LOF 0.62 → 0.28), so the clean-history requirement applies to both;
  - Isolation Forest is weakest in this setting unless ψ is raised and training data contain anomalies.
  - The outline's hypothesis "LOF is better than IF on contextual anomalies" holds clearly (0.62 vs 0.03).
- **Drift: the outline's expectation that ML wins is only partly supported.**
  - ML scores *react* most to injected drift, the **autoencoder** most of all (paired AUC 0.72-0.91 with a rolling
    reference, ahead of LOF 0.65-0.84 and IF 0.56-0.88).
  - But on a real stream that also drifts naturally, that reaction rarely becomes an alarm attributable to the
    injected change: the autoencoder alarms on 51 % of clean weeks (rolling) and 89 % (fixed reference), so at most
    a few drifted weeks are attributable. Classical KS/PSI tests with a rolling reference give the best operating
    point.
- **Combining both** (`a8_hybrid.md`):
  - The ML partner was selected on the independent seed-0 injection from LOF and the autoencoder at thresholds of
    the 95th, 98th and 99th percentile of training scores. The **autoencoder at the 99th percentile** won (seed-0 F1
    0.70, vs 0.65 for the best LOF setting); stricter thresholds win because the rules already catch the easy cases.
  - "Rules OR autoencoder" raises recall (0.64 → 0.72) but lowers F1 at every rate (1 %: 0.44 vs 0.55; 5 %: 0.68 vs
    0.72; 10 %: 0.74 vs 0.76);
  - the gain is concentrated where rules are blind: outlier recall 0.002 → 0.26 (F16); other types are unchanged.

### 7.5 DuckDB vs BigQuery
Same deterministic rule suite, same 60,862 test rows (5 % injection, seed 1):

| Engine | Flagged rows | Time | Notes |
|---|---:|---:|---|
| Great Expectations (pandas) | 2,369 | 20.0 s | 68 expectations incl. statistical; row-level result format |
| DuckDB SQL (on Parquet) | 2,369 | 0.15 s | generated from the same rule profile |
| BigQuery SQL (console) | 2,369 | 0.50 s | 29.3 MB processed; drift-metrics query 0.23 s, 4.7 MB |

- **Identical outputs:** the three engines flag identical rows, all 56 per-rule counts match, and the weekly drift
  metrics differ by less than 1e-13.
- **Interpretation:**
  - The *checks are portable*: a rule suite defined once can run in the local engine and in the warehouse.
  - Pushed down as SQL, they are 40-130× faster than row-level GX validation in pandas.
  - At this data size BigQuery's time is dominated by fixed job overhead. Its advantage (distributed execution,
    storage/compute separation) only shows at sizes beyond one machine, which this experiment does not claim to test.
  - ML detectors cannot be pushed down in the same way. They need the data extracted and a trained model, which
    argues for running them as periodic batch jobs at rest (Section 4.4).
- **ML cost on the same machine** (`a6_runtime.md`; feature building + fit on about 50k training rows + scoring about
  60k test rows, 5 %):

  | Method | Seconds per run | Peak Python memory |
  |---|---:|---:|
  | Rules, Great Expectations (validation only, incl. the 10.3 extensions) | 20.5 | – |
  | Isolation Forest | 7.3-10.0 | about 87-90 MB |
  | **Autoencoder** | 9.2-11.6 | about 87-90 MB |
  | LOF | 9.4-10.1 | 87 MB, up to 236 MB at k = 100 |

  All three ML methods run in seconds at this size, so cost does not decide between them here. The difference is in
  how they scale: the autoencoder and Isolation Forest score each row independently and scale linearly, while LOF
  needs a nearest-neighbour search whose cost and memory grow with data size and k (Section 3.2.2).

---

## 8. Discussion

### 8.1 Interpretation (mechanisms from Chapter 3)
- **Rules are exact on specifiable anomalies** because the anomaly *is* the violated condition. They are blind to
  anything whose abnormality depends on context (category, time window), as Section 3.1.4 predicts.
- **LOF beats IF on contextual anomalies** because LOF compares an instance with its *local* density. A 200-BRL item
  among 20-BRL items of the same category sits in a sparse local region, while IF's random axis-parallel splits see
  a globally ordinary price (Hariri et al.'s criticism of IF in 3.2.1).
- **The autoencoder is close to LOF on contextual anomalies** because it reconstructs the *joint* pattern of a row:
  a price that is normal globally but inconsistent with the category, weight and freight of the same row cannot be
  reconstructed well, so its error rises. It is weak on collective outliers (0.11) because each row of a burst is
  individually plausible and reconstruction looks at one row at a time; LOF does better (0.36) because a burst of
  similar rows still lies in a sparse region relative to the clean history. It has the best precision-recall balance
  of the ML methods (F1 0.50, PR-AUC 0.61) and higher precision than LOF (0.38 vs 0.29), because reconstruction error
  grows smoothly with the size of the deviation, so mild natural variation scores lower than in LOF, where any sparse
  neighbourhood raises the score.
- **IF's weakness here is subsampling.** With many rare, heterogeneous anomaly types, a ψ = 256 sample usually
  contains none of them, so isolation happens on natural extremes (expensive items, long deliveries) instead. Liu et
  al.'s ψ = 256 recommendation was derived for a single, homogeneous anomaly class.
- **Contaminated training hurts LOF and the autoencoder.** Injected anomalies in the training data create dense
  micro-clusters (LOF; duplicates especially) or patterns the network learns to reconstruct (autoencoder). This is
  exactly Section 3.2.3's warning. In aggregate PR-AUC LOF is hurt more (0.59 → 0.36) than the autoencoder
  (0.61 → 0.52), but on contextual outliers the autoencoder suffers most (0.59 → 0.12): with anomalies in the
  training set it learns to reconstruct them. IF behaves the other way because it can only split on features that
  vary in its sample.
- **The autoencoder reacts most to drift but cannot use it.** Its weekly score rises with any shift in the joint
  profile of a batch, injected or natural. With only 45 reference weeks it cannot learn which natural shifts are
  normal, so its alarm threshold is crossed by natural 2018 drift as often as by the injected one.
- **ML precision is limited by natural drift.** Many ML false positives are clean 2018 rows that differ from 2017
  (faster deliveries, new sellers, price changes). An unsupervised model cannot tell "new but correct" from "wrong".
- **Drift detection is limited by the stream's own variability.** Weekly mean price varies ±15 % naturally, so a 10 %
  shift is inside the noise for any detector. Fixed references go stale and rolling references absorb slow drift.

### 8.2 Implications and best practice
1. **Use rules first for everything that can be specified:** not-null, formats, allowed values, ranges, keys,
   foreign keys, functional dependencies, cross-field rules. They are precise, explainable and cheap, and can run as
   SQL inside the warehouse.
2. **Learn rule parameters from a clean profile and refresh them on a schedule.** Static value sets go stale (F2).
3. **Avoid global statistical rules on skewed columns.** If used, prefer per-group (contextual) bounds or treat them as
   warnings. Global z-score/IQR rules cost far more precision than they add recall.
4. **Add one ML detector trained on trusted history** for contextual and collective anomalies:
   - the **autoencoder** when precision and a manageable review queue matter (best ML F1 0.50 and PR-AUC 0.61; the
     best partner for rules; linear scoring cost);
   - **LOF** when catching contextual and collective anomalies matters most (recall 0.62 / 0.36 vs 0.59 / 0.11) and
     the data size allows a neighbour search;
   - Isolation Forest only with a large ψ and training data that contain anomalies.
   Train on data that is as clean as possible: contaminated training costs both the autoencoder and LOF most of their
   contextual-outlier recall (F9).
5. **Do not OR the two into a single alarm. Tier them:**
   - rule violations are **errors** (precision 0.82: block, quarantine or fix);
   - ML-only flags are **warnings** for review. The warning tier is the autoencoder at the 99th percentile of its
     training scores; 27 % of warnings are real anomalies in the demo, about 5× the 5 % base rate.
   - Each alarm carries its explanation: the violated rules and dimension, or the most deviating features.
   - This is what the packaged tool `dqmon` implements (`src/dq/monitor.py`, `src/dq/cli.py`).
6. **Monitor drift with a rolling reference and effect-size-aware tests (KS + PSI)**, calibrated so that the false-alarm
   rate on recent history is acceptable. Expect natural business drift to be the main source of alarms. ML detectors
   on weekly summaries (the autoencoder especially) react strongly to drift but cannot tell injected from natural
   drift with about a year of reference weeks; use them as a drift *score* to inspect, not as the alarm.
7. **Keep master data reachable for checks.** The anomalies no statistic can see (orphan keys) are found only by
   lookups across services.

This answers the third objective (usefulness for monitoring distributed data processing): neither approach alone is
sufficient. A tiered hybrid, rules as the precise first line and ML as a review layer for what rules cannot express,
is the practical configuration.

### 8.3 Limitations
- **Synthetic anomalies:** injected anomalies are a proxy for real failures. Their parameters (e.g. the
  contextual-outlier cap of 260 BRL, burst size 25) influence the per-type results.
- **One dataset, one domain:** Olist, Brazilian e-commerce, 2017-2018.
- **Simulated pipeline:** distribution is simulated on one machine; BigQuery represents the cloud layer but was run at
  small scale.
- **Weekly batches:** batch-level only; streaming detection is not evaluated.
- **ML thresholds:** the training-score percentile is a heuristic; F1 is sensitive to it.
- **Autoencoder scope:** one fully connected architecture with a small grid (bottleneck, hidden width) and fixed
  training settings; other designs (deeper, variational, sequence-aware for collective anomalies) may behave
  differently. In Track B it learns from only 45 weekly vectors.
- **Residual natural anomalies:** the clean reference may still contain them; they count as false positives for every
  method equally.
- **Truly collective anomalies are not solved:** with freight inflated by only x1.2-1.5 per row, no record-level
  method exceeds 0.35 recall, and the best (global modified z-score) pays for it with very low precision (10.4).
- **In-warehouse ML was tested on one seed and one rate only** (10.6), with the 26 features that BigQuery ML's
  automatic standardisation can take; the result is indicative, not a full comparison.

### 8.4 Threats to validity
- **Internal validity:**
  - Label correctness is guarded by 31 unit tests (each injector changes exactly the labeled cells) and
    non-overlapping injection.
  - Rule fairness is guarded by learning rules from the clean profile only, but the same author wrote the injector and
    the rules, and every schema subtype has a rule that checks exactly it.
  - **Circularity of the clean reference:** the clean reference was produced by removing rows that violate payment,
    timestamp-order and completeness conditions (`sql/duckdb/clean_reference.sql`), and the rule baseline checks the
    same conditions with the same 1-BRL tolerance. The rules therefore have almost no false positives on clean data by
    construction; their only false positives come from stale value sets. The rules' precision (0.83) and their
    100 % recall on schema subtypes are expected, not discovered. The held-out types (10.1) are the test that does
    not have this property: there `rules_det` falls to F1 0.64 and 0.29 recall on the held-out subtypes.
  - **Feature engineering encodes the anomalies for ML:** `drv_price_vs_category` is a per-category price rule
    written as a feature; `drv_payment_diff`, the durations, `badparse_*` and `null_*` play the same role for payment,
    timestamp-order, format and completeness errors. With the domain-free `raw` set (10.2), PR-AUC drops by
    0.11-0.13 (autoencoder, LOF) and ML recall on duplicates, payment mismatches, malformed ids and FD violations
    falls to 5-12 %. Part of "ML detects X" is "the feature engineer anticipated X".
  - **Rule baseline strength:** the main baseline has no per-category or windowed rules. Adding them (10.3) changes
    the per-type picture for collective outliers (a windowed rule reaches LOF's recall) but not for contextual ones.
  - Hyperparameters were tuned on an independent seed, not on the evaluation seeds. The seed-0 injection still used
    the 2018 test rows; re-tuning on an injected Oct-Dec 2017 window that never reads 2018 changes PR-AUC by at most
    0.015 in 11 of 12 cases (0.048 once, in the holdout's favour) and no ranking (10.5).
  - Results are stable across 5 seeds (sd ≤ 0.03).
- **External validity:** e-commerce transactions with one schema; anomaly mixes in real pipelines differ in
  proportion and form; a different domain may favour different methods.
- **Construct validity:**
  - Record-level F1 treats all errors equally, while in practice a missed orphan key may cost more than a false alarm.
  - Track B shows that "detection" depends on the definition: raw alarms vs alarms attributable to the injected
    change. The paired design was chosen to measure the latter.
  - Precision/recall do not capture interpretability, which is addressed qualitatively (explanations in the tool).

---

## 9. Conclusion - material

### 9.1 Summary of findings (one paragraph per method)
- **Rules (Great Expectations):** best overall F1 (0.72 at 5 %) and precision (0.83). Near-perfect on schema,
  integrity, missing values and key duplicates; blind to contextual and collective outliers. Statistical rules add
  recall on point outliers at a large precision cost on skewed data.
- **Isolation Forest:** weakest with literature defaults (ROC-AUC 0.62). It improves with a large subsample and
  contaminated or transductive training (ROC-AUC 0.84), but stays behind on contextual anomalies (0.03). It has the
  fewest drift false alarms but low sensitivity.
- **LOF:** best on contextual (0.62) and collective (0.36) outliers and best ROC-AUC (0.89) when trained on clean
  history. It is the most sensitive to contaminated training data (PR-AUC 0.59 → 0.36) and the most expensive.
- **Autoencoder:** best precision-recall balance of the ML methods (F1 0.50, PR-AUC 0.61 at 5 %) and close to LOF on
  contextual outliers (0.59), but weak on collective ones (0.11). Contaminated training costs it little in aggregate
  (PR-AUC 0.61 → 0.52) but most of its contextual-outlier recall (0.59 → 0.12). It reacts most of all methods to
  drift (paired AUC up to 0.91), yet natural drift keeps it from raising usable drift alarms. It is the ML component
  of the recommended hybrid (selected on seed 0) and of the `dqmon` tool.
- **Hybrid:** a tiered combination of rules (errors) and one ML detector (warnings) is the recommended configuration.
- **Infrastructure:** the same rule suite ran with identical results in GX, DuckDB and BigQuery.

### 9.2 Fulfillment of objectives (map these to the official objectives' wording)
- **Theoretical objectives** (data quality, anomaly taxonomy, detection approaches, distributed architecture) are
  realised as the conceptual basis of every injector, rule and model (sections 2-4 → `docs/PROGRESS.md`, "How the
  code maps to the theory chapters").
- **Practical objective "implement rule-based and ML detection":** done. Implementation and experiments are in 6 and
  7.1-7.3.
- **Practical objective "compare them on e-commerce data in a distributed setting":** done. Track A and B, 3 rates ×
  5 seeds, simulated multi-service pipeline, DuckDB and BigQuery (7.4-7.5).
- **"Evaluate usefulness for monitoring":** done. The tiered hybrid recommendation, the best-practice list and the
  packaged `dqmon` tool (8.2).

### 9.3 Future work
- Streaming and near-real-time detection (on-load validation).
- Configurable-schema version of `dqmon`.
- Learned thresholds or conformal calibration for ML scores.
- Validation on real labeled incidents from production pipelines (10.4 uses the dataset's own natural anomalies,
  whose labels come from the same conditions the rules check).
- Group-level detectors for truly collective anomalies (subtle bursts, 10.4).
- In-warehouse ML with feature preprocessing done in SQL (`TRANSFORM`) so BigQuery ML sees the same scaling as
  the local models, over all seeds and rates; a multi-terabyte run.
- Source-level injection that propagates through the ETL (D3's realistic variant).
- Other deep models (e.g. variational autoencoders, deep SVDD).

---

## 10. Review extensions: stress tests of the comparison (2026-10-09)

Specified before the first run in `docs/decisions.md` D11-D16; extra rule thresholds tuned on seed 0 only, like the
ML models. Outputs: `results/review/`, tables `results/tables/r1-r7*.md`, figures `r7_scale.png`,
`r8_heldout_recall.png`. Script: `scripts/run_review.py` (+ `tune_rules.py`, `tune.py --holdout`, `scale_test.py`,
`bigquery_ml_bundle.py`, `make_review_report.py`). `rules_det` reproduces table a1 exactly (max |difference| 0.0
over 60 runs), so nothing in sections 7-9 moved.

### 10.1 Held-out anomaly types (D11; tables r3, r3b; figure r8)
Six error types that no rule and no feature was written for, chosen from the causes in Section 2.3: unit shift
(kg recorded as g, m as cm), swapped price/freight, upstream mean imputation, a +3 h timezone shift of one timestamp,
category text truncated to 12 characters, a stale but valid customer state. They make up 30 % of the anomalies
(5 % rate, 5 seeds).

| | rules_det | rules_ext | LOF (clean, structural) | LOF (clean, raw) | Autoencoder (clean, structural) | IF (transductive) |
|---|---:|---:|---:|---:|---:|---:|
| F1, all anomalies | **0.642** | 0.640 | 0.379 | 0.300 | 0.454 | 0.376 |
| Recall, held-out types | 0.287 | 0.310 | **0.459** | 0.388 | 0.400 | 0.204 |
| unit_shift | 0.005 | 0.020 | **0.965** | 0.975 | 0.824 | 0.177 |
| swapped_values | 0.008 | 0.115 | **0.734** | 0.775 | 0.732 | 0.278 |
| truncated_text | **1.000** | 1.000 | 0.589 | 0.190 | 0.554 | 0.677 |
| timezone_shift | **0.690** | 0.693 | 0.118 | 0.164 | 0.074 | 0.040 |
| upstream_imputation | 0.008 | 0.018 | 0.192 | 0.096 | 0.103 | 0.025 |
| stale_reference | 0.012 | 0.018 | 0.138 | 0.121 | 0.101 | 0.025 |

- This is the first test in the project where the rules were **not** written for the anomalies. The rules still win
  overall F1 (they keep the main anomalies), but on the held-out types ML catches more (0.46 vs 0.29).
- **ML wins where a value is implausible in combination** (a 0.4 g product with 30 cm sides; a freight larger than
  the price) and nothing violates a written condition. This is the strongest evidence in the thesis for Section 3.3's
  claim that ML finds unanticipated errors.
- **Rules win by accident** where a held-out error happens to break an existing rule: truncated categories leave the
  allowed value set, and a +3 h shift of the purchase time puts it after the approval time in 69 % of orders.
- **Nobody catches "valid but wrong" values** (stale state, mean imputation): the wrong value is common and fits
  every pattern. Only a cross-check against a source of truth would.

### 10.2 Domain-free features (D12; tables r2, r2b, r2c)
`raw` = signed-log numbers, weekday and hour of each timestamp, frequency-encoded categories and null flags. No
durations, ratios, category-relative price or structural flags. (A first version encoded timestamps as days since a
fixed origin; every 2018 row then lay outside the 2017 range and LOF flagged 85 % of rows. Month was dropped for the
same reason. Those runs are archived in `results/review/buggy_raw_v1/` and not used.)

| Tuned, 5 % | PR-AUC structural → raw | F1 structural → raw |
|---|---:|---:|
| Autoencoder (clean) | 0.612 → 0.480 | 0.498 → 0.364 |
| LOF (clean) | 0.595 → 0.482 | 0.414 → 0.316 |
| Isolation Forest (transductive) | 0.264 → 0.135 | 0.394 → 0.253 |

- With raw features, ML recall on duplicates, payment mismatches, malformed ids, FD violations and
  delivered-before-purchase falls from 52-100 % to **5-16 %**: those detections came from features that encode the
  rule.
- **Contextual outliers survive partly:** LOF 0.62 → 0.39, autoencoder 0.59 → 0.31. About a third (LOF) to half
  (autoencoder) of ML's contextual advantage was the hand-made `drv_price_vs_category` feature; the rest is learned
  from the joint distribution of price, category frequency and product dimensions.
- Missing values (null flags) and point outliers are detected equally well with either set.
- **Interpretation for the thesis:** feature engineering is where domain knowledge enters an "unsupervised" detector.
  An honest statement of the ML results is "ML with domain features" in 7.1-7.4, and the raw numbers here as the
  lower bound.

### 10.3 Stronger rule baseline (D13; tables r1, r1b)

| Variant (5 %, mean of 5 seeds) | Precision | Recall | F1 @ 1 % | F1 @ 5 % | F1 @ 10 % |
|---|---:|---:|---:|---:|---:|
| rules_det (unchanged) | 0.826 | 0.642 | 0.553 | 0.722 | 0.756 |
| + z-score / **log** z-score | 0.403 / 0.492 | 0.748 / 0.738 | 0.202 / 0.261 | 0.524 / 0.590 | 0.659 / 0.705 |
| + modified z / **log** modified z | 0.150 / 0.330 | 0.835 / 0.758 | 0.064 / 0.157 | 0.254 / 0.460 | 0.408 / 0.611 |
| + IQR / **log** IQR | 0.146 / 0.248 | 0.846 / 0.795 | 0.062 / 0.113 | 0.249 / 0.378 | 0.402 / 0.541 |
| + key vs loaded history (`hist`) | 0.826 | 0.644 | 0.554 | 0.724 | 0.756 |
| + per-category price band (`ctx`) | 0.706 | 0.695 | 0.437 | 0.700 | 0.761 |
| + windowed freight residual (`burst`) | 0.823 | 0.684 | 0.563 | **0.747** | 0.781 |
| rules_ext (det + hist + ctx + burst) | 0.710 | 0.738 | 0.449 | 0.724 | **0.786** |

- **Log-scaling is the right fix for skewed amounts** and roughly doubles the precision of modified z and IQR, but
  global statistical rules still cost more precision than they add recall. The Section 3.1.2 recommendation stands,
  with "on log scale" added.
- **`hist`** closes the retry-duplicate gap (0.953 → 1.000): a retry whose original was loaded in December 2017 is
  only visible against loaded history, not inside the test window.
- **`burst`** is the one rule extension that clearly pays off: a rolling median over 15 consecutive orders of one
  seller state catches 0.40 of collective outliers (LOF 0.36) and raises F1 to 0.747. Collective anomalies *can* be
  written as an ordinary window-function rule once someone anticipates them.
- **`ctx`** catches only 0.20 of contextual outliers at its F1-optimal threshold (99.9th percentile of the category's
  2017 log price), vs LOF 0.62 / autoencoder 0.59. Lower thresholds catch more but flag clean 2018 rows because prices
  shifted between years (seed-0 grid in `tuning_rules_grid.csv`). **ML's contextual-outlier advantage survives a
  rule written for it.**
- Rekeyed duplicates stay undetectable for every method (max 0.07 for rules, 0.08 for ML).

### 10.4 Subtle collective outliers and real anomalies (D14, D15; tables r4, r5, r5b)
**Subtle bursts** (freight x1.2-1.5 instead of x1.8-2.6, each value unremarkable alone):

| Collective recall | strong bursts | subtle bursts |
|---|---:|---:|
| rules_det + modified z (global, raw scale) | 0.715 | 0.347 |
| rules_det + burst | 0.401 | 0.004 |
| LOF (clean, structural) | 0.357 | 0.177 |
| Autoencoder (clean, structural) | 0.109 | 0.076 |
| Isolation Forest | 0.04 | 0.03 |

The original "collective" outliers were largely mild point outliers (a global bound already caught 72 %). Truly
collective anomalies defeat every record-level method; the windowed rule's threshold, tuned on strong bursts, is too
high for subtle ones. This needs group-level detection (Track B-style) with its own threshold.

**Real anomalies** (the 1,019 rows the clean reference removed from 2018, among 61,415 rows):

| | Precision | Recall | PR-AUC |
|---|---:|---:|---:|
| rules_det | 0.704 | 1.000 (by construction) | – |
| LOF, clean 2017 history, structural | 0.128 | 0.839 | 0.828 |
| Autoencoder, clean 2017 history, structural | 0.204 | 0.829 | 0.815 |
| Autoencoder / LOF, **uncleaned** 2017 history | 0.06 / 0.04 | 0.17 / 0.19 | 0.08 / 0.10 |
| Isolation Forest (transductive) | 0.223 | 0.673 | 0.215 |

- Rule recall is 100 % because these conditions *defined* the anomalies (circularity, 8.4); it is reported only for
  completeness.
- **ML trained on clean history finds most real anomalies** (missing categories, payment mismatches, dated-but-not-
  delivered), but only 3-14 % of the 185 real impossible-timestamp orders: real carrier-before-purchase errors are a
  few hours, much smaller than the injected ones.
- **Trained on the uncleaned history, ML misses 81-88 % of them.** The same errors recur in 2017 (2.2 % of rows), so
  the models learn them as normal. This is the real-data version of F9 and the clearest practical argument for
  "rules first, then train ML on rule-clean history".

### 10.5 Tuning without the test period (D15; table r6)
`tune.py --holdout` fits on Jan-Sep 2017 and validates on injected Oct-Dec 2017. It selects the same key settings
(IF ψ = 8192, autoencoder 16/32 for clean training, LOF k = 100 for contaminated training). Where it differs, PR-AUC
moves by at most 0.015 in 11 of the 12 (configuration, rate) cells; the exception is the transductive autoencoder at
10 %, which *improves* (0.475 → 0.523, ROC-AUC 0.787 → 0.815). LOF (clean) gets k = 20, the default (F1 0.414 → 0.380,
PR-AUC 0.595 → 0.592). **The original tuning did not leak the test period in any way that changes a conclusion.**

### 10.6 Scale and the warehouse (D16; table r7, figure r7)
| Engine / model | Rows | Seconds |
|---|---:|---:|
| Rules, DuckDB SQL | 60,862 / 608,620 / 3,043,100 / **6,086,200** | 0.11 / 0.28 / 1.33 / **2.69** |
| Rules, Great Expectations (pandas) | 60,862 / 304,310 | 21.3 / 32.4 |
| Isolation Forest fit (ψ 8192) | 50k / 200k / 500k training rows | 0.3 / 0.8 / 2.0 |
| Autoencoder fit | 50k / 200k / 500k | 1.9 / 3.9 / 4.9 |
| LOF fit (k = 50) | 50k / 200k / 500k | 1.6 / 23.8 / **215** |
| LOF score 608k rows | (trained on 50k / 500k) | 17 / 220 |

- The SQL rules flag **exactly k times** the 1x rows at every factor (checked), i.e. the generated SQL is correct at
  any size, and DuckDB checks 2.3 M rows/s on one laptop.
- LOF's neighbour search grows super-linearly (fit x140 for x10 data); Isolation Forest and the autoencoder stay
  near-linear and score 600k rows in under 6 s. At warehouse scale LOF needs subsampling or approximate neighbours;
  this is the operational reason to prefer the autoencoder as the ML tier.
- **BigQuery run (2026-10-12, `notebooks/02_bigquery_ml.ipynb`, Python client, table r8):**
  - **Rules at scale in the warehouse.** BigQuery builds 10x and 100x copies of the test table itself and runs the
    generated rule SQL on them. It flags exactly **23,690 of 608,620** and **236,900 of 6,086,200** rows, identical
    to DuckDB. The 6.1 M-row query takes **1.3 s** (2.46 GB scanned, 126 slot-seconds). The rule checks are portable
    and correct at warehouse scale.
  - **ML inside the warehouse.** A BigQuery ML autoencoder (32-16-32, 40 iterations) and a k-means detector (8
    clusters) were trained on clean 2017 features. `ML.DETECT_ANOMALIES` at contamination 0.05 (= D8) then flagged
    the 2018 test rows. BigQuery ML standardises every column itself, so both engines use the **26 features that
    vary in training**; the 32 flags that never fire in 2017 cannot be passed through that standardisation.

    | 5 %, seed 1, same 26 features | Precision | Recall | F1 | ROC-AUC | PR-AUC |
    |---|---:|---:|---:|---:|---:|
    | Local autoencoder (PyTorch) | 0.262 | 0.345 | 0.298 | 0.729 | 0.313 |
    | BigQuery ML autoencoder | 0.201 | 0.270 | 0.231 | 0.658 | 0.218 |
    | BigQuery ML k-means | 0.192 | 0.288 | 0.231 | 0.669 | 0.208 |
    | *Local autoencoder, all 58 features (main grid)* | 0.384 | 0.714 | 0.499 | 0.884 | 0.602 |

  - The two autoencoders agree on 92 % of flags, but the scores correlate only moderately (Spearman 0.37).
    BigQuery's autoencoder is clearly weaker on contextual outliers (0.11 vs 0.59). The likely cause is its own
    mean/std standardisation of every column, which differs from the robust scaling the features were designed
    for; this was not tested separately.
  - Training cost 17 min wall time and 25.8 GB processed; scoring 60k rows took 1.5 s. The whole session processed
    28.6 GB (first attempt about 31 GB), each about 3 % of the free 1 TiB of queries per month; the 60-day default table expiry suggests the project runs in the BigQuery sandbox.
  - **First attempt, archived** (`results/bigquery_ml/attempt1_variance_floor/`): the constant columns got
    N(0, 1e-3) noise. BigQuery standardised that noise to unit variance, so any test row where such a flag fired
    scored ~30,000 SD out. That model found the flag-type errors and no contextual outliers at all (0.00). This is
    reported only as a methodological pitfall.
  - **Why no Isolation Forest or LOF in BigQuery:** BigQuery ML has no built-in Isolation Forest or LOF (its
    anomaly detection covers autoencoder, k-means, PCA and time-series models). Both can be imported as ONNX models
    and scored with ML.PREDICT; a local check converts them with skl2onnx at opset 17 (16 MB and 21 MB, limit
    450 MB) with scores equal to scikit-learn's (max difference 3e-7 and 6e-6). Training stays outside the
    warehouse either way, and the import needs a Cloud Storage bucket, so it was not run. The assignment does not
    require it (`docs/COVERAGE.md`).
  - **Interpretation:** rules move into the warehouse unchanged and lossless. ML can run there too, but it is not a
    drop-in move. Built-in preprocessing changes what the model sees, and the features that make the local models
    strong (never-seen flags) need re-engineering first. For this thesis, the extract-and-score design (ML at rest,
    outside the warehouse) is the better-supported option.

### 10.7 What changes in the conclusions
1. **Rules first** stands, and is stronger: the rules' precision partly reflects the circular clean reference, but
   on held-out errors and real anomalies the rules still have the best F1 and precision.
2. **"ML finds what nobody anticipated"** is now supported directly (unit shifts, swapped columns: 0.73-0.97 vs
   ≈0.01), but must be stated with its limits: part of the main-grid ML result came from domain features (10.2), and
   "valid but wrong" values defeat both approaches.
3. **Contextual outliers remain ML's clearest win** after a per-category rule is added; **collective outliers do
   not**: a windowed rule matches LOF on strong bursts, and nothing works on subtle ones.
4. **Train ML on rule-clean history** is the most important operational recommendation (10.4: recall 0.83 vs 0.17 on
   real anomalies).
5. **Prefer the autoencoder over LOF as the ML tier** also for cost at scale (10.6).
6. **Distributed claim, final:** the rule suite is portable and exact at warehouse scale (6.1 M rows in 1.3 s in
   BigQuery, identical counts). ML runs best extracted and scored at rest; BigQuery ML works but is weaker on the
   same inputs (PR-AUC 0.22 vs 0.31) and cannot take the never-seen-flag features as they are.
7. **On load vs at rest (10.9):** most rule-detectable errors (83 %) can be stopped on load in the service that
   owns the data; cross-service errors (orphan keys, dependencies, payment mismatches) only centrally. The
   architecture of 4.4 therefore needs both placements, with the ML tier at rest.

### 10.8 Correction: LOF threshold reference (D17, 2026-10-12)
The calculations audit (`docs/COVERAGE.md` section 5) found that the 95th-percentile threshold for LOF was computed
from `score_samples` on the training rows. With `novelty=True` each training row is then its own nearest
neighbour (distance 0), so training LOF values are biased low and the threshold too low. The reference is now the
in-sample `negative_outlier_factor_` of the fit (`dq.models.training_scores`), used in Track A, Track B, the
hybrid, the review experiments and `dqmon`. Every LOF threshold-dependent result was rerun; IF, the autoencoder
and the rules are unchanged (checked against a snapshot).

- ROC-AUC and PR-AUC are threshold-free and unchanged; the transductive regime used in-sample LOF already.
- LOF precision rises slightly, recall falls slightly: tuned clean at 5 % F1 0.405 → 0.414 (P 0.275 → 0.285,
  R 0.767 → 0.762); default clean 0.356 → 0.380. Contextual / collective recall 0.63 / 0.37 → 0.62 / 0.36;
  held-out recall 0.465 → 0.459.
- Track B, rolling reference: LOF false alarms 0.50 → 0.41 and attributable detections up to 12 % (from ≤ 6 %).
- The hybrid partner is still the autoencoder at q0.99 (seed-0 F1 0.695 vs 0.652 for the best LOF setting).
- No ranking or conclusion changes.
- The F1 columns of `results/tables/tuning_grid.csv` for LOF predate the fix; selection used PR-AUC, so the chosen
  parameters are unaffected.


### 10.9 Validation on load in the source services vs centrally (D18; table r9)
Section 4.4 contrasts checks run while data are loaded with checks run on the integrated data at rest. The rule
suite was split by placement (`dq.placement`): a rule runs on load in a source service when every column it reads
belongs to that service and it needs no other service's master data; otherwise it can run only centrally. Of the
84 rules, 77 can run on load (orders 43, catalog 20, payments 12, customers 2) and 7 only centrally (three foreign
keys, product → category, payment = items + freight, and the per-category and burst rules). On load, each weekly
batch is validated on its own, with everything loaded before it as history. A new **timeliness rule** (`fresh`)
checks the hours from purchase to load against the clean 2017 range (2-170 h, rounded outward to whole hours;
Section 3.1.1 names freshness as the rule-based timeliness check).

| 5 %, 5 seeds | Precision | Recall | F1 |
|---|---:|---:|---:|
| On load, per batch | 0.786 | 0.499 | 0.610 |
| On load + `fresh` (no history needed) | 0.798 | 0.536 | 0.641 |
| On load + key vs own loaded history (`hist`) | 0.798 | 0.536 | 0.641 |
| Central, rules_det (main baseline) | 0.826 | 0.642 | 0.722 |
| Central, rules_det + hist + fresh | 0.826 | 0.644 | 0.724 |

Where each injected anomaly can first be caught (5 seeds pooled): **54 %** on load at its source service (orders
40 %, catalog 10 %, payments 2 %, customers 2 %), **11 %** only after integration, 36 % by no rule. So about
**83 % of what the rules catch can be stopped before it enters the central store**.

- **Only visible after integration:** orphan foreign keys, product → category violations and payment mismatches
  (on load ≤ 2 %, centrally 100 %). Each is a relation between two services' records, which is exactly the
  integration error class of Section 2.3 (no global view at the source).
- **Caught at the source:** format, status, range and timestamp-order violations, missing values and in-batch
  duplicates, all at 100 % in the service that owns the column.
- **Retry duplicates show the cost of batch-local checks:** a per-batch uniqueness check finds 0.7 % of them,
  because the copy arrives in a later batch. Either a key check against the service's own loaded history or the
  stateless freshness rule finds 100 %. The central scan finds 95.3 %; it misses retries whose original was loaded
  in December 2017, before the scanned period. The freshness rule fully overlaps with the history check here,
  because a retry is by definition a late load; on the held-out timezone shifts it adds 1.2 points (0.690 → 0.702).
- **Precision is lower on load** (0.79 vs 0.83) because the false positives come from a local rule (the stale
  seller-state set in the catalog service) and stay, while the cross-service detections are lost.
- **Held-out types** (same run on `injection_heldout`) show the same split: truncated text is caught in the catalog
  service and 70 % of timezone shifts in the orders service; the rest are found by no rule at either placement.
- **Cost:** in GX on pandas, validating 36 weekly batches one by one took 372 s against 13 s for one central run,
  almost entirely GX's fixed setup per validation call (the rows are the same). This is a property of this
  validator, not of on-load checking; the SQL rules (7.5) have no such per-call overhead. The `fresh` rule exists
  in the GX suite only, not yet in the generated SQL.
- **Simplification:** a service's view is the projection of the central row onto the columns it owns. A real catalog
  error would affect every order item of that product; here it affects one row, as everywhere in Track A.
- **Implication for 8.2:** run the service-local rules on load, where they stop most errors before integration;
  keep the cross-service rules (keys, dependencies, reconciliations) and the ML tier at rest on the integrated data.

---

## Appendix: how to reproduce everything
See the README "Quick start". In short:
```bash
python -m dq.etl --reingest
python scripts/tune.py
python scripts/run_track_a.py
python scripts/run_track_b.py
python scripts/eval_hybrid.py
python scripts/make_report.py
python scripts/bigquery_bundle.py export   # then the console steps
python scripts/bigquery_bundle.py compare
dqmon demo
# review extensions (section 10)
python scripts/tune_rules.py                  # ctx / burst thresholds on seed 0
python scripts/tune.py --holdout              # ML tuning without the test period
python scripts/run_review.py all              # rules, raw, heldout, subtle, natural (~2.5 h, keep the Mac awake)
python scripts/run_review.py holdout
python scripts/scale_test.py
python scripts/run_placement.py              # on-load vs central validation (~2 h)
python scripts/make_review_report.py
python scripts/bigquery_ml_bundle.py export   # or run notebooks/02_bigquery_ml.ipynb, which does all four steps
python scripts/bigquery_ml_bundle.py run      # needs GOOGLE_APPLICATION_CREDENTIALS = the thesis credential
python scripts/bigquery_ml_bundle.py compare
python scripts/bigquery_ml_bundle.py cleanup
```
- Total compute is about 4 hours on a laptop (8 cores), dominated by LOF.
- All configuration is in `configs/`.
- Library versions are in each `results/*/run_info.json`.
