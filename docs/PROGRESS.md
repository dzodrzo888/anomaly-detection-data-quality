# Progress tracker: practical part of the thesis

Last updated: 2026-10-09

## Phase status

| # | Phase | Status | Code / output | Thesis chapter it feeds |
|---|-------|--------|---------------|-------------------------|
| 0 | Design decisions | done | `docs/decisions.md` (D1-D10) | Methodology |
| 1 | Environment and repo | done | `.venv` (Python 3.12), `pyproject.toml`, `requirements.txt` | Reproducibility appendix |
| 2 | Acquire and profile data | done | `data/raw/` (Olist), `docs/natural_issues.md`, `notebooks/01_profiling.ipynb` | Dataset description |
| 3 | Simulated distributed pipeline | done | `src/dq/ingest.py` (4 source services), `sql/duckdb/etl_fact_order_items.sql` | Architecture (Ch. 4 applied) |
| 4 | Clean reference | done | `sql/duckdb/clean_reference.sql`, `results/tables/clean_removals.md` | Dataset description |
| 5 | Anomaly injection | done | `src/dq/inject/` (19 subtypes + 4 drift types), `tests/test_injectors.py` (31 tests) | Methodology (injection) |
| 6 | Rule baseline (GX) | done | `src/dq/rules/` (68 expectations, 4 variants) | Methodology + Results |
| 7 | ML detectors | done | `src/dq/features.py`, `src/dq/models/` (IF, LOF, AE) | Methodology + Results |
| 8 | Experiments | done (Track A: 3 rates x 5 seeds; Track B: 9 scenarios x 2 references x 5 seeds) | `scripts/tune.py`, `scripts/run_track_a.py`, `scripts/run_track_b.py`, `scripts/make_report.py` | Results |
| 9 | BigQuery layer | done (manual console run, 2026-10-04): GX = DuckDB = BigQuery row for row | `src/dq/rules/sql_rules.py`, `scripts/bigquery_bundle.py`, `results/bigquery/` | Architecture + Results |
| 10 | Writing | not started | | Ch. 5-9 |
| 12 | Review extensions | done: held-out types, raw features, stronger rules, subtle bursts, natural anomalies, holdout tuning, scale test, BigQuery ML + 100x rule run (2026-10-12) | `scripts/run_review.py`, `tune_rules.py`, `tune.py --holdout`, `scale_test.py`, `bigquery_ml_bundle.py`, `notebooks/02_bigquery_ml.ipynb`, `results/review/`, `results/bigquery_ml/`, tables r1-r8 | Results 7.x / Discussion / Threats (writeup section 10) |
| 11 | Optional tool | done: `dqmon` CLI (fit / scan / rules / demo), 3 tests | `src/dq/monitor.py`, `src/dq/cli.py`, `scripts/eval_hybrid.py` | Discussion (practical implications) |

## How the code maps to the theory chapters

| Theory section | Implemented as |
|---|---|
| 2.1 Data quality dimensions | Every injected subtype and every rule is tagged with a dimension (C/V/U/K/S) |
| 2.2.1 Missing values (MCAR/MAR/MNAR) | `inject/missing.py`: `mcar`, `mar` (depends on category), `mnar` (depends on price), `placeholder` |
| 2.2.2 Duplicate records | `inject/duplicates.py`: `exact`, `near`, `retry` (later batch), `rekeyed` |
| 2.2.3 Integrity constraints (key, inclusion, functional dep.) | `inject/schema.py`: 8 subtypes incl. `orphan_fk`, `fd_violation`, cross-attribute |
| 2.2.4 Point / contextual / collective outliers (Chandola) | `inject/outliers.py` |
| 2.2.5 Data drift | `inject/drift.py` + `drift_detect.py` (Track B) |
| 2.3 Causes (creation, transmission, integration) | Retry duplicates, orphan keys across services, malformed text timestamps in the landing table |
| 3.1.1 Deterministic rules | `rules/gx_suite.py`: completeness, validity, uniqueness, consistency |
| 3.1.2 z-score, modified z-score, IQR | `rules/profile.py:statistical_bounds` |
| 3.1.3 Great Expectations | GX 1.23 ephemeral context, `result_format=COMPLETE` -> row-level predictions |
| 3.2.1 Isolation Forest | `models/iforest.py` |
| 3.2.2 LOF | `models/lof.py` (novelty mode + classical in-sample mode) |
| 3.2.3 Autoencoder | `models/autoencoder.py` (PyTorch, d-64-b-64-d) |
| 4.1 Distributed processing, batch | 4 source schemas in DuckDB, weekly `_batch_id`, `_source_loaded_at` |
| 4.2 DuckDB | local engine for ingest, ETL, cleaning, profiling |
| 4.3 BigQuery | `sql/bigquery/` (same checks in BigQuery SQL) |
| 4.4 On-load vs at-rest validation | record-level rules (on-load capable) vs. batch-level drift (at rest) |

## Findings log (raw material for the Results and Discussion chapters)

1. **Deterministic rules behave as Section 3.3 predicts.** On the 5 % dataset, GX deterministic rules reach ~100 % recall on
   schema violations, missing values and key-based duplicates, but 0 % on contextual and collective outliers and ~1 % on
   "rekeyed" duplicates (a retry that created a new line item). Precision 0.82, recall 0.65, F1 0.73.
2. **Stale value sets cause false positives (Section 3.1.4, Redyuk et al.).** All deterministic false positives come from
   `in_set:seller_state` (404 rows) and `in_set:product_category` (15): sellers from states never seen in 2017 appear in 2018.
3. **Statistical rules on skewed data over-flag (Section 3.1.2).** Modified z-score and IQR flag 4-8k clean rows per column
   on price, freight and weight; precision drops to ~0.15. The plain z-score flags fewer rows (inflated std), as Leys et al. warn.
4. **LOF and the autoencoder detect what rules miss.** Contextual outliers: LOF 66 %, AE 35 % recall (rules 0 %); collective:
   LOF 41 %, AE 22 % (rules 0 %, modified z-score 75 % via freight bounds). ROC-AUC ~0.89 for both (clean training regime).
5. **Isolation Forest with psi = 256 underperforms (ROC-AUC 0.62-0.72).** With ~19 rare, heterogeneous anomaly subtypes, a
   256-row subsample rarely contains any of them, so trees seldom split on the relevant feature. psi = 8192 lifts ROC-AUC to 0.85.
   This qualifies Liu et al.'s recommendation, which was made for a homogeneous anomaly class.
6. **In-sample LOF is masked by duplicates.** Fitted transductively, exact duplicates are each other's nearest neighbours
   (distance 0), and ROC-AUC falls to 0.56. Novelty-mode LOF (fit on history) does not have this problem.
7. **Natural drift dominates batch monitoring.** With 2017 as a fixed reference, every method except IF alarms on 82-94 % of
   clean 2018 weeks (2018 freight changes, debit-card share, category mix, faster deliveries, the May 2018 truckers'
   strike). A rolling 8-week reference cuts false alarms (tests 26 %, IF 6 %) but also absorbs slow drift.
   Track B is therefore evaluated against a paired no-drift control (attributable detections, same-week paired AUC).
8. **Large-sample KS tests are oversensitive.** With ~40k reference rows, every week differs "significantly"; an effect-size
   floor (D > 0.1) is required.

9. **Contaminated training data hurts density and reconstruction models, but helps Isolation Forest** (tuning grid on the
   independent seed-0 injection, PR-AUC, `results/tables/tuning_grid.csv`): LOF k=20 drops from 0.61 (clean) to 0.17
   (contaminated); the autoencoder from 0.65 to 0.50. Isolation Forest rises from 0.11 to 0.30, because it only splits on
   features that vary inside its training sample. This confirms Section 3.2.3 for autoencoders and shows LOF is even more
   sensitive. Larger k partly protects LOF (0.17 -> 0.39 at k=100) because injected duplicates form tiny dense clusters.
10. **The same rules give identical results in GX and in warehouse SQL.** The deterministic suite, generated as DuckDB SQL
    from the same learned profile, flags exactly the same 2,369 rows (0 disagreements on 60k rows) in 0.26 s vs 19 s in
    GX/pandas. Supports Section 4.4: rule checks can be pushed down into the warehouse; ML checks need the data extracted.

## Final results (all seeds) - see results/tables/ and results/figures/

11. **Overall (5 %, mean of 5 seeds):** deterministic rules F1 0.72 (P 0.83, R 0.64) beat every ML detector at its operating
    threshold: autoencoder [tuned, clean] F1 0.50 (PR-AUC 0.61), LOF [tuned, clean] 0.41 (PR-AUC 0.60), Isolation Forest
    [tuned, transductive] 0.39 (PR-AUC 0.26). Adding statistical rules raises recall to 0.75-0.85 but precision collapses
    (z-score F1 0.52, modified z / IQR 0.25). Std over seeds is small (<= 0.03), so the ranking is stable.
12. **Complementarity (table a2):** rules ~100 % on schema, missing, key-based duplicates and 0 % on contextual/collective
    outliers; LOF catches 63 % of contextual and 37 % of collective outliers, the autoencoder 59 % / 11 %. Nobody catches
    rekeyed duplicates (max 24 %). ML misses orphan foreign keys (5-10 %) and functional-dependency violations (~55 %):
    a valid-looking id or category carries no statistical signal. A hybrid (rules + LOF/AE) is the natural design.
13. **Rates:** F1 drops for every method at 1 % (rules 0.55, AE 0.20-0.23), as expected from base rates; PR-AUC of LOF/AE
    stays ~0.52, i.e. ranking quality does not depend on contamination when trained on clean data.
14. **Drift (Track B):** the ML detectors *react* most to injected drift (same-week paired AUC 0.72-0.91 with a rolling
    reference vs 0.50-0.72 for GX batch rules and 0.50-0.76 for KS/PSI tests), but at their calibrated thresholds almost
    none of that turns into attributable alarms (<= 15 % with a rolling reference), because natural 2018 drift already keeps the alarm rate at
    50 % (AE, LOF, rules) on the no-drift control. KS/PSI with a rolling reference has the best operating point
    (26 % false alarms, 41 % attributable detection for +25 % freight, 24 % for +50 % price). Isolation Forest has the
    fewest false alarms (6.5 %) but low sensitivity. With a fixed 2017 reference, false alarms are 82-94 % for all but IF.

15. **Three engines, one answer (Section 4.2-4.4).** The deterministic suite flags the same 2,369 of 60,862 rows in
    Great Expectations (pandas, 20 s), DuckDB SQL (0.15 s) and BigQuery SQL (0.50 s, 29.3 MB scanned); all 56 per-rule
    counts match and the weekly drift metrics differ by < 1e-13. BigQuery was run manually in the console from
    `exports/bigquery_bundle/` (regenerate with `scripts/bigquery_bundle.py export`). Two dialect traps had to be handled
    for equivalence: `GREATEST` ignores NULLs in DuckDB but not in BigQuery, and datetime differences use `DATETIME_DIFF`.
    At this size BigQuery's latency is dominated by fixed job overhead; the point is portability of the checks, not speed.

16. **"Rules OR ML" raises recall but not F1 (scripts/eval_hybrid.py, `results/tables/a8_hybrid.md`).** Selected on
    seed 0 (autoencoder, threshold q0.99 of clean-training scores; LOF and q0.95/0.98 were worse), reported on seeds 1-5:
    at 5 % the hybrid reaches P 0.64 / R 0.72 / F1 0.68 vs rules alone P 0.83 / R 0.64 / F1 0.72 (1 %: 0.44 vs 0.55;
    10 %: 0.74 vs 0.76). The gain is concentrated where rules are blind: outlier recall 0.26 vs 0.002; other types are
    unchanged. ML false positives are mostly clean 2018 rows that differ from 2017 (natural drift).
    **Practical consequence (Phase 11):** the packaged monitor keeps two severity tiers instead of one OR-flag: rule
    violations are *errors* (P 0.82), ML-only flags are *warnings* for review (27 % of warnings are real anomalies in the
    demo, ~5x the base rate), each with the violated rules or the most deviating features as explanation.

## Review extensions (2026-10-09) - see docs/THESIS_WRITEUP.md section 10

17. **The main comparison is partly circular.** The clean reference was built by removing rows that break the same
    conditions the rules check (same 1-BRL tolerance); every schema injector has its own rule. Rule precision and
    100 % schema recall are expected by construction.
18. **Held-out anomaly types** (no rule or feature written for them): rules_det recall 0.29 vs LOF 0.46, autoencoder
    0.40. ML catches unit shifts (0.97) and swapped columns (0.73) that rules miss (≈0.01); rules catch truncated text
    (1.00) and a timezone shift (0.69) by accident; "valid but wrong" values (stale state, mean imputation) defeat both.
    Overall F1 still favours rules (0.64 vs 0.45).
19. **Domain features carry part of the ML result.** With the domain-free `raw` set, PR-AUC drops 0.612 → 0.480
    (autoencoder) and 0.595 → 0.482 (LOF); recall on structural errors falls to 5-16 %; contextual recall keeps
    LOF 0.39 / AE 0.31 (from 0.62 / 0.59).
20. **Stronger rules:** log-scale statistical rules double modified-z precision but still lose F1; a key-vs-history
    rule fixes retry duplicates (1.00); a windowed burst rule matches LOF on collective outliers (0.40 vs 0.36, F1
    0.747, the only extension that beats rules_det); a per-category price band catches only 0.20 of contextual
    outliers at its best threshold (ML keeps that advantage).
21. **Truly collective anomalies (x1.2-1.5 bursts) defeat every record-level method** (max 0.35, at very low precision).
22. **Real anomalies:** ML trained on clean history finds 83-84 % of the 1,019 natural anomalies (PR-AUC ~0.82);
    trained on the uncleaned history it finds only 12-19 % - recurring errors are learned as normal.
23. **Tuning on a 2017 holdout** changes no conclusion (PR-AUC within 0.015 in 11 of 12 cells).
24. **Scale:** DuckDB SQL rules check 6.1 M rows in 2.7 s with exactly k x the flagged rows; LOF fit grows x140 for
    x10 data (215 s at 500k rows); IF and the autoencoder stay near-linear.
25. **BigQuery at scale and BigQuery ML:** BigQuery runs the rule SQL on 6.1 M rows in 1.3 s with exactly the same
    counts as DuckDB. A BigQuery ML autoencoder on the same 26 features is weaker than the local one (PR-AUC 0.22 vs
    0.31, contextual recall 0.11 vs 0.59, 92 % flag agreement); k-means is similar (0.21). BigQuery ML's automatic
    standardisation cannot take the never-seen-flag features, which are what make the local models strong.
26. **LOF threshold fix (D17):** the LOF threshold now uses in-sample training LOF instead of novelty scores of the
    training rows (self-neighbour bias). LOF F1 rises 0.004-0.024 (tuned clean 5 %: 0.405 -> 0.414), AUCs unchanged,
    rolling Track B false alarms 0.50 -> 0.41. No ranking or conclusion changes; all LOF numbers in the docs updated.
27. **On load vs central (D18):** 77 of 84 rules can run on load in the service that owns the columns. 54 % of the
    injected anomalies can be caught there (83 % of what the rules catch), 11 % only centrally (orphan keys, FD,
    payment mismatch). Per-batch uniqueness misses retry duplicates (0.7 %); history or the new freshness rule
    (purchase-to-load lag, timeliness) catches all of them. F1 on load 0.64 vs central 0.72.

## Open items / decisions for the author

- [x] Autoencoders are in the assignment (D1, confirmed by the author).
- [x] BigQuery console run done; no credentials were stored on the Mac and the work account was not used.
- [x] BigQuery ML and the 0.6 M / 6.1 M-row rule run (2026-10-12, `notebooks/02_bigquery_ml.ipynb`), with a
      thesis-only credential in `~/.config/gcloud-thesis/` (never the work gcloud login). Created tables and models
      were deleted afterwards; the five rule-run tables remain (they expire 2026-12-03).
- [ ] Check the Olist licence (CC BY-NC-SA 4.0 on Kaggle) before any public demo of a tool (Phase 11).
