# Design decisions (Phase 0)

Each decision has one line of justification. This file feeds the methodology chapter.

## D1. Autoencoders are in scope
Three ML detectors: Isolation Forest (isolation-based), LOF (density-based), autoencoder (reconstruction-based).
*Why:* Chapter 3.2 already introduces all three paradigms. Minimum viable result is IF + LOF; the autoencoder extends it.
**Status:** confirmed by the author; autoencoders are part of the assignment.

## D2. Two evaluation tracks
- **Track A, record level:** every row of the central table is labeled clean or anomalous (type + subtype). Metrics: precision, recall, F1, ROC-AUC, PR-AUC; recall per anomaly type.
- **Track B, batch level (drift):** data are cut into weekly batches (`_batch_id`); a batch is labeled drifted or not. Detectors see batch summary statistics. Metrics: detection rate, false-alarm rate, detection delay.
*Why:* drift (Section 2.2.5) is a property of a distribution over time, not of a single row.

## D3. Anomalies are injected into the central table
Injection operates on `warehouse.fact_order_items_clean` (stable `_row_id`). Source-level behaviour is emulated by the injectors themselves (retry duplicates land in a later batch; orphan keys reference ids absent from the source services).
*Why:* keeps label lineage exact; the source-level variant is listed as future work.

## D4. Rule baseline is built from the clean training profile, not from the injector
The expectation suite uses (a) generic data-quality practice (not-null for required columns, ID/timestamp format, allowed value sets, key uniqueness, referential integrity, timestamp ordering) and (b) thresholds learned from the **clean 2017 training data** (ranges, statistical bounds). It never reads the injection config.
*Why:* avoids "rules tuned to the injected anomalies" (fairness). Caveat stated in the thesis: the same author wrote both.

## D5. Training regime ablation for ML models
Each ML model is trained twice: on the clean 2017 data (`clean`) and on the injected 2017 data (`contaminated`, realistic).
*Why:* Section 3.2.3 claims contaminated training data hurts autoencoders; this tests it.

## D6. Time-based split
Train = purchases in 2017 (49,755 rows, 52 weekly batches). Test = 2018-01 to 2018-08 (60,396 rows, 35 batches).
*Why:* matches how monitoring works (fit on the past, check the present) and is required for drift.

## D7. Landing table stores identifiers and timestamps as text
The central table keeps IDs and timestamps as `VARCHAR`, numbers as `DOUBLE`.
*Why:* source services deliver JSON/CSV; type and format validity is checked downstream, which makes format and type violations (Section 2.2.3) observable.

## D8. Thresholds for ML binary decisions
A row is flagged if its score exceeds the 95th percentile of the scores on the training data (configurable). ROC-AUC and PR-AUC are threshold free. An "oracle best-F1" is reported only as an upper bound and labeled as such.
*Why:* the true contamination rate is unknown in production; percentiles of training scores are what a practitioner can set.

## D9. Duplicates: the later copy is the anomaly
Injected copies receive a new `_row_id` and are labeled; the original stays clean. Rules flag all but the first-loaded occurrence of a key (ordered by `_source_loaded_at`, then `_row_id`).
*Why:* in practice the re-sent record is the one to drop.

## D10. Non-overlapping injection
A row receives at most one anomaly, so per-type recall is interpretable.

# Review extensions (2026-10-09)

Added after an external review of the repository against the thesis text. Each extension was specified before
its first run; the parameters that are tuned are tuned on the seed-0 injection only, like the ML models.
The original results (`results/track_a`, `results/track_b`, tables a*/b*) are unchanged; `rules_det` reproduces
them exactly. New outputs live in `results/review/` and tables `results/tables/r*.md`.

## D11. Held-out anomaly types
Six subtypes (`inject/novel.py`: unit_shift, swapped_values, upstream_imputation, timezone_shift, truncated_text,
stale_reference) that no rule and no feature was written for, chosen from the causes in Section 2.3.
*Why:* the main injection and the rule suite were written by the same author and map one to one (every schema
subtype has "its" rule), so the main comparison cannot test the claim that ML finds what nobody anticipated.
Caveat: the held-out types were chosen by someone who knows the rule suite; some are visible to it by accident,
some by design are not. They are a probe, not an unbiased sample of real errors.

## D12. Domain-free `raw` feature set for the ML detectors
Numbers, calendar parts of timestamps (weekday, hour), frequency-encoded categories, null flags - no durations, ratios,
category-relative price or structural flags.
*Why:* the `base` ablation still contains hand-made features (e.g. `drv_price_vs_category` is a per-category price
rule written as a feature). `raw` measures how much of the ML result is feature engineering.

## D13. Stronger rule baseline
Log-scale statistical rules (`logz`, `logmodz`, `logiqr`), uniqueness against already-loaded batches (`hist`),
a per-category price band (`ctx`) and a windowed freight-residual rule for bursts (`burst`). `ctx` and `burst`
thresholds are selected on seed 0 by F1 (`scripts/tune_rules.py`, `configs/tuned_rules.yaml`).
*Why:* a reviewer can argue that "rules get 0 % on contextual/collective outliers" only shows that nobody wrote
such rules; these variants show what a rule author who anticipates them achieves.

## D14. Subtle collective outliers
A second injection (`configs/injection_subtle_collective.yaml`) with freight x1.2-1.5 instead of x1.8-2.6.
*Why:* with x1.8-2.6 each row is a mild point outlier on its own (global modified z-score already caught 72 %);
the subtle version is closer to Chandola's definition (only the group is anomalous).

## D15. Natural anomalies and tuning without the test period
- The 1,019 rows that the clean reference removed from 2018 (`docs/natural_issues.md`) are used as a real-anomaly
  test set, labelled by removal reason. Rules check the same conditions that defined the removal, so rule recall
  is high by construction; the ML results are the informative part.
- `scripts/tune.py --holdout` tunes on an injected Oct-Dec 2017 validation window (fit on Jan-Sep 2017) and never
  reads 2018. Configurations whose selection changes are re-evaluated (`run_review.py holdout`).

## D16. Scale and in-warehouse ML
- `scripts/scale_test.py`: the rule SQL on 1x-100x replicated data in DuckDB (counts checked to scale exactly),
  GX at small factors, and ML fit/score times vs training size.
- `scripts/bigquery_ml_bundle.py`: an autoencoder and k-means detector in BigQuery ML on the same feature matrix,
  with ML.DETECT_ANOMALIES at contamination 0.05 (= D8), plus the rule SQL on 10x / 100x copies built inside
  BigQuery. **Run on 2026-10-12** with the Python client from `notebooks/02_bigquery_ml.ipynb`, using a thesis-only
  credential. Both engines use the 26 features that vary in training: BigQuery ML standardises every column itself,
  and a first attempt that gave constant columns a tiny-noise variance floor turned them into pure noise (archived
  in `results/bigquery_ml/attempt1_variance_floor/`). The autoencoder trains for 40 iterations without early
  stopping (its default stopping halted at 11). The dataset lives in `europe-west3`, not the EU multi-region
  (`configs/bigquery.yaml` corrected).

## D17. LOF threshold reference (fix, 2026-10-12)
- The D8 threshold needs the training-score distribution. For LOF in novelty mode, `score_samples` on the training
  rows makes each row its own nearest neighbour and biases the scores low (scikit-learn warns about this). LOF now
  stores the in-sample `negative_outlier_factor_` at fit time, and every caller takes training scores through
  `dq.models.training_scores` (Track A, Track B, the hybrid, `run_review.py`, `dqmon`).
- Rerun only what depends on it: `run_track_a.py --models lof --merge`, Track B, the hybrid, and
  `run_review.py raw heldout subtle natural holdout --models lof` (merges, replacing only the LOF rows).
  Threshold-free metrics and every other method are unchanged; the effect is in write-up 10.8.

## D18. On-load validation in the source services and a freshness rule (2026-10-13)
- Placement rule (`dq.placement`): a check runs on load in a source service when every column it reads is owned by
  that service and it needs no other service's master data; otherwise only centrally. Column ownership follows
  the ETL (`sql/duckdb/etl_fact_order_items.sql`). A service's view is the projection of the central row onto its
  columns, so the existing injections and labels are reused unchanged.
- `scripts/run_placement.py` validates the 2018 test period batch by batch (history = everything loaded before)
  and compares with the central run, at 5 % for seeds 1-5 on the base and held-out injections.
- Timeliness rule `fresh:load_lag`: hours from purchase to load inside the clean 2017 range, rounded outward to
  whole hours (2-170 h). The exact empirical maximum flagged 5 clean 2018 rows by seconds; an SLA is stated in
  hours. It is an extension family (`rules_det+fresh`), so `rules_det` and the engine-equivalence result are
  unchanged. Not yet in the generated SQL.
