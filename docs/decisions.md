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
