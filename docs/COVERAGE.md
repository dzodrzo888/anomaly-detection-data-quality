# Coverage check: faculty assignment and thesis chapters 2-4 vs the practical part

Checked on 2026-10-12 against the official assignment text and the thesis draft (chapters 2-4). For each
requirement: where it is implemented, where the evidence is, and what (if anything) is missing.
Legend: **covered** / **partly** / **not covered**.

---

## 1. Faculty assignment

| Requirement (assignment wording) | Status | Evidence |
|---|---|---|
| Apply IF, LOF and autoencoders to detect anomalies in e-commerce transaction data | covered | `src/dq/models/`, Track A (3 rates × 5 seeds × 3 training regimes), table a1 |
| Compare the algorithms with one another | covered | tables a1-a6, writeup 7.1-7.4 |
| Compare them with traditional rule-based data quality checks | covered | GX suite (68 expectations) + z / modified z / IQR, stronger variants (r1); tables a1, a2, r1 |
| Evaluate suitability for monitoring data quality in distributed data processing | covered | tiered hybrid (a8), drift monitoring (Track B), scale test (r7), engine portability (7.5, r8), `dqmon` |
| Dataset of e-commerce transaction logs with **synthetic anomalies inserted** | covered | Olist (≈110k order items, 4 source services), 19 injected subtypes + 6 held-out + 4 drift types; 1,019 natural anomalies as an extra check |
| Data **processed using DuckDB** | covered | ingest, ETL, cleaning, profiling, rule SQL, scale test up to 6.1 M rows |
| Data **processed using BigQuery** | covered | rule SQL (identical rows to GX and DuckDB), weekly drift metrics, rules on 0.6 M / 6.1 M rows built inside BigQuery, BigQuery ML autoencoder and k-means (r8) |
| ML performance experimentally evaluated and compared with the traditional approach | covered | P / R / F1 / ROC-AUC / PR-AUC, recall per subtype, 5 seeds, fairness stress tests (writeup section 10) |

**Is running IF and LOF *inside* BigQuery required?** No. The assignment asks that the dataset be processed with
DuckDB and BigQuery and that the algorithms be applied to it; it does not ask that the algorithms run in the
warehouse. Chapter 4.4 of the thesis itself argues that ML checks need a representative sample and run as batch jobs
at rest, which is the design used. BigQuery ML has no Isolation Forest or LOF. Both can be imported as ONNX models
(see section 4), which is an optional extension, not a requirement.

---

## 2. Thesis chapter 2: data quality and anomalies

| Section | Status | Implemented as / evidence | Gap |
|---|---|---|---|
| 2.1 Dimensions: accuracy, completeness, consistency, timeliness, uniqueness, validity | covered | every injector and rule tagged with a dimension; drift (Track B) for timeliness as the thesis maps it in 2.2.5 | No **freshness / latency** rule (age of the newest record, late-arriving loads), although 3.1.1 names it as the rule-based way to check timeliness. Optional: a lag rule `_source_loaded_at - purchase_ts` would also catch the late retry duplicates. |
| 2.2.1 Missing values: MCAR, MAR, MNAR | covered | `inject/missing.py` (mcar, mar by category, mnar by price) + disguised placeholders | - |
| 2.2.2 Duplicates, near duplicates, integration without global id | covered | exact, near, retry (later batch), rekeyed (new key, same content) | - |
| 2.2.3 Integrity constraints: intra- and inter-relational, key / inclusion / functional dependency, conditional constraint ("if X then not null") | covered | `inject/schema.py` (8 subtypes); rules: unique key, FK lookups, FD product→category, `not_null_if_delivered` | - |
| 2.2.4 Point / contextual / collective outliers (Chandola) | covered | `inject/outliers.py`; subtle bursts as truly collective (r4) | - |
| 2.2.5 Data drift (input distribution, not concept drift) | covered | 4 drift types × intensities, paired no-drift control (Track B) | - |
| 2.3 Causes: creation, transmission (retries, truncation), integration (no global id) | covered | retry duplicates in later batches, orphan keys across services, truncated text, unit shift, column swap (held-out types) | - |
| 2.3 Consequences / costs | partly | runtime and memory per method (a6, r7) | business cost of errors is discussed only qualitatively (fine for the thesis) |

## 3. Thesis chapter 3: detection approaches

| Section | Status | Evidence | Gap |
|---|---|---|---|
| 3.1 Rules are interpretable, each alert maps to a violated rule | covered | rule hit matrix (a7), `dqmon` reports violated rules + dimension | - |
| 3.1.1 Completeness, validity, uniqueness, consistency checks; placeholders not caught unless specified | covered | GX suite; placeholder recall 0.91 (only those that also break a range / set rule) | freshness rule (see 2.1) |
| 3.1.2 z-score (masking, Leys), modified z (MAD, 3.5), IQR (skew → false alarms) | covered | all three + log-scale versions (r1); the skew and masking effects are measured (F3) | - |
| 3.1.3 Great Expectations, expectation suites, row-level results, several backends | partly | GX 1.x on pandas with row-level results; the same rules as generated SQL on DuckDB and BigQuery | GX's own SQL backend (running the suite *through* GX on DuckDB/BigQuery) is not used; the thesis claims the capability, the build shows equivalent SQL instead. Mention it in the text. |
| 3.1.4 Only anticipated problems, contextual/collective hard, stale thresholds, maintenance burden | covered | held-out types (r3), stale value sets → all rule false positives (F2), per-category and windowed rules (r1) | maintenance burden argued qualitatively |
| 3.2 Unsupervised learning is the standard because labels are rare | covered | all detectors unsupervised; labels used only for evaluation and seed-0 tuning | - |
| 3.2.1 Isolation Forest: ψ = 256, 100 trees, score s(x, ψ), linear cost, weak on combined-attribute anomalies | covered | default and tuned ψ (finding F5), contextual recall 0.03, scale test | - |
| 3.2.2 LOF: k sensitivity, quadratic cost, contextual anomalies | covered | k grid (tuning_grid), fit x140 for x10 data (r7), contextual recall 0.62 | high-dimensional distance concentration not tested separately |
| 3.2.3 Autoencoder: reconstruction error, contaminated training hurts, hyperparameter sensitivity, low interpretability | covered | clean vs contaminated (F9, r5), grid, top deviating features in `dqmon` | - |
| 3.3 Complementarity; ML better for contextual anomalies and drift | covered | per-type table a2; drift claim **not** supported at usable thresholds (F14) | - |

## 4. Thesis chapter 4: architecture

| Section | Status | Evidence | Gap |
|---|---|---|---|
| 4.1 Several independent services, central integration, batch vs stream | covered | 4 source schemas → ETL → central table, weekly batches | streaming out of scope (stated) |
| 4.2 DuckDB as embedded columnar engine | covered | the whole local pipeline, 2.3 M rows/s rule checks | - |
| 4.3 BigQuery: serverless, storage/compute separation, same query at any size | covered | identical rule SQL and results from 60k to 6.1 M rows, job stats (r8) | storage/compute separation itself is not measured (not needed) |
| 4.4 On-load vs at-rest validation; rules can run per record, ML needs a representative sample | partly | rules run per weekly batch (on-load capable), ML and drift checks at rest; BigQuery ML shows ML is not a drop-in move into the warehouse | no separate on-load ingestion step is simulated; the argument is made from where each check *can* run |

---

## 5. Calculations audit (2026-10-12)

Checked: metric definitions (`dq/evaluate.py`), score signs of every detector, threshold rule D8, splits and label
alignment, report aggregation (mean ± sd over seeds), and 15 numbers quoted in the write-up against the CSVs.

| Item | Result |
|---|---|
| Precision / recall / F1 / ROC-AUC / PR-AUC (scikit-learn), oracle best-F1 | correct |
| Recall per subtype on test rows only; duplicate copies labelled, originals clean | correct |
| Isolation Forest score = -`score_samples` = s(x, ψ); LOF score = LOF value; AE = per-row MSE | correct |
| Time split by `_batch_id` (robust to malformed timestamps); labels joined by `_row_id` | correct |
| Track B paired control, attributable detections, paired AUC | correct (paired AUC is the share of drifted weeks whose score rose; not a classical ROC-AUC, named as defined) |
| Transductive regime at 5 %: threshold = 95th percentile of the test scores themselves, so flag rate = 5 % = contamination and precision ≈ recall by construction | correct; now stated in write-up 5.7 |
| **LOF threshold reference (bug, fixed):** the 95th-percentile threshold for LOF (clean / contaminated regimes, Track B, hybrid, `dqmon`) was taken from `score_samples` on the training rows. In novelty mode each training row is then its own nearest neighbour, which biases training LOF low (scikit-learn warns about this). Fixed by using the in-sample `negative_outlier_factor_` (`dq.models.training_scores`). All LOF threshold-dependent results were rerun (D17, write-up 10.8): LOF F1 +0.004 to +0.024 (tuned clean at 5 %: 0.405 → 0.414), ROC-AUC / PR-AUC unchanged, rolling Track B false alarms 0.50 → 0.41; IF, autoencoder and rules identical to before; no ranking changes. | fixed |
| Write-up numbers vs CSVs (15 spot checks) | all match to the stated precision; "rekeyed max 0.24" is 0.25 across all configurations(corrected) |
| Track B "ML at most 12 % attributable" | wrong before the fix: IF reaches 15 % (+50 % price); corrected |
| LOF F1 columns of `tuning_grid.csv` | predate the fix; selection used PR-AUC, so the chosen parameters are unaffected |

---

## 6. Optional extensions (not required by the assignment)

| Extension | Effort | Notes |
|---|---|---|
| IF and LOF scored **inside** BigQuery via ONNX import | ~1-2 h | Verified locally: both convert with skl2onnx at opset 17 (BigQuery uses ONNX Runtime 1.12), 16 MB (IF) and 21 MB (LOF, it carries the training set) against a 450 MB limit, and the ONNX scores equal scikit-learn's (max difference 3e-7 and 6e-6). BigQuery imports ONNX only from Cloud Storage: a bucket in the project is needed (the project has none yet). |
| Freshness / late-arrival rule (timeliness, 3.1.1) | ~30 min | `_source_loaded_at - purchase_ts` lag; would also catch late retry duplicates |
| GX run through its SQL datasource on DuckDB / BigQuery (3.1.3) | ~1 h | shows the "same suite on several backends" claim with GX itself |
