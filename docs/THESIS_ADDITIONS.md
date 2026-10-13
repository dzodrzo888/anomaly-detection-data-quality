# What to add to the thesis text (from the 2026-10-09 review)

For the author. The thesis PDF itself was not changed. This file lists what the text should gain, chapter by chapter,
with draft paragraphs you can adapt. Numbers come from `docs/THESIS_WRITEUP.md` section 10 and `results/tables/r*.md`.
The BigQuery run was completed on 2026-10-12 (`notebooks/02_bigquery_ml.ipynb`, table r8); its numbers are filled in below.

---

## 1. Introduction: research gap and contributions

The current gap ("direct empirical comparisons between rule-based and ML approaches are still limited") is overstated:
Abedjan et al. (2016), Raha (Mahdavi et al., 2019), Redyuk et al. (2021), REIN (Abdelaal et al., 2023), GATE (Shankar
et al., 2023) and DQuaG (Dong et al., 2025) all compare rule or constraint checks with learned or outlier detectors,
some on injected errors. Narrow the gap to what is actually new here.

**Draft:**
> Prior work compares constraint-based and statistical error detectors on benchmark datasets (Abedjan et al., 2016;
> Abdelaal et al., 2023) or validates whole data batches with learned models (Redyuk et al., 2021; Shankar et al.,
> 2023). What is missing is a record-level, error-type-stratified comparison of an industrial rule framework (Great
> Expectations) with the three main families of unsupervised detectors (isolation, density, reconstruction) on
> realistic relational ETL output, where the same rule logic is run unchanged on a local engine and in a cloud
> warehouse, and where the comparison is stress-tested for the biases that such comparisons usually carry: rules
> written for the injected errors, features that encode the errors, and models tuned on the test period.

**Contributions (list in 1.x):**
1. A labelled, reproducible benchmark on Olist with 19 injected error subtypes, 6 held-out subtypes and 1,019 real
   anomalies.
2. A per-type comparison of GX rules, statistical rules, Isolation Forest, LOF and an autoencoder (3 rates, 5 seeds).
3. Fairness stress tests: held-out error types, a domain-free feature set, a stronger rule baseline, tuning without the
   test period.
4. Evidence that the rule suite is portable across engines and exact at warehouse scale (6.1 M rows in BigQuery),
   while ML is better extracted and scored at rest: BigQuery ML runs, but is weaker on the same inputs.
5. A tiered monitoring design (rules = errors, ML = warnings) packaged as `dqmon`.

---

## 2. Theory: small additions

- **2.2 taxonomy:** add *"valid but wrong" values* (a stale but valid state, a mean-imputed amount) as a class that is
  neither a constraint violation nor a statistical outlier. Section 10.1 shows that both approaches miss it. Cite the
  error catalogue by Bhadauria, Harmouch, Naumann, Srivastava & Ehrlinger (2026, arXiv 2604.09277) if you want a
  recent formal taxonomy.
- **2.2.4 collective anomalies:** add one sentence saying that a collective anomaly is only anomalous as a group;
  burst rows that are individually extreme are point anomalies that happen to cluster. The results distinguish the two
  (10.4).
- **2.3 causes:** the held-out types are concrete examples you can cite as illustrations: a unit change between
  services, a column-mapping bug, a VARCHAR length limit, timezone conversion, stale master data.

---

## 3. Approaches

- **3.1.2 statistical rules:** add that z-score, modified z-score and IQR are normally applied to log-transformed
  amounts when the distribution is right-skewed, and that the thesis tests both. Results: log scaling roughly doubles
  precision but does not beat the deterministic suite (table r1).
- **3.1.3 frameworks:** add two or three sentences on Deequ (Schelter et al., 2018), TFDV (Breck et al., 2019) and Soda
  as alternatives, and note that Deequ also offers anomaly detection on time series of data-quality metrics. That is
  the batch-level idea of Track B.
- **3.1.4 limitations:** you can now point forward to evidence: a rule written for contextual outliers catches only
  20 % of them at its best threshold (prices drift), while a windowed rule handles collective bursts (40 %, LOF 36 %).
- **3.2:** add the point that feature engineering is where domain knowledge enters an "unsupervised" detector. The
  thesis measures it with a domain-free feature set.
- **3.3 comparison:** replace the last paragraph (the gap) with the narrowed version from section 1 and a short
  related-work list:

| Work | What it compares | What it does not do (gap you fill) |
|---|---|---|
| Abedjan et al., PVLDB 2016 | rule, pattern, outlier and duplicate detectors on 5 real datasets | no IF/LOF/AE, no GX |
| Mahdavi et al. (Raha), SIGMOD 2019 | ensembles of rule/pattern/outlier detectors | same |
| Redyuk et al., EDBT 2021 | novelty detection on batch statistics vs Deequ/TFDV-style rules | batch level only, no GX, no relational ETL |
| Abdelaal et al. (REIN), EDBT 2023 | 38 detection and repair methods incl. FD rules, IF, IQR, on injected and real errors | no GX, no warehouse portability, no per-type fairness tests |
| Shankar et al. (GATE), CIKM 2023 | partition summaries vs rule and threshold baselines | partition level |
| Dong et al. (DQuaG), EDBT 2025 | graph-NN validator vs constraint baselines on injected errors | no GX/IF/LOF, no e-commerce |
| Han et al. (ADBench), NeurIPS 2022 | 30 detectors on 57 generic datasets | no rule baseline (supports your claim) |
| Komeili Zadeh, Leiden BSc thesis, 2026 | ML vs range checks in an ETL pipeline with injected anomalies | weather/electricity data, no GX, no BigQuery |
| Martínková, VŠE BSc thesis, 2025 | rules vs ML vs profiling vs LLMs on DQ errors | check dataset/tools; same school, cite it |

---

## 4. Distributed architecture: say what is actually shown

Chapter 4 promises more distribution than the experiments use. Either keep the chapter shorter or add an explicit
"what this thesis demonstrates" paragraph at the end of 4.4.

**Draft (4.4, closing paragraph):**
> In this thesis the distributed setting is represented in three ways. (1) The data come from four independent
> source services that are integrated by an ETL step, which is where the cross-service errors arise (orphan keys,
> retries, payment mismatches). (2) The rule suite is generated once and executed unchanged in an embedded engine
> (DuckDB) and in a serverless warehouse (BigQuery); both flag identical rows. (3) Scaling is measured: the rules as
> SQL check 6.1 million rows in 2.7 s on one machine and their results scale exactly with the data. The ML detectors,
> by contrast, need the data extracted into a feature matrix, and LOF's cost grows super-linearly (215 s to fit
> 500,000 rows). In BigQuery the rule suite flags exactly the same rows on a 6.1-million-row copy of the test data in
> 1.3 s. An autoencoder trained inside BigQuery ML reaches PR-AUC 0.22, against 0.31 for the same architecture
> trained locally on the same 26 features (92 % flag agreement, Spearman ρ = 0.37). Moving ML into the warehouse is
> possible but not lossless, because the built-in standardisation changes what the model sees. The experiments do
> not test multi-terabyte scale or streaming validation.

**Draft (4.4, on load vs at rest, with results from write-up 10.9):**
> The same suite was split by where each rule can run. A rule can run on load in a source service when all the
> columns it reads belong to that service; otherwise it needs the integrated data. 77 of the 84 rules are local.
> Validated batch by batch on load, they catch 54 % of the injected anomalies, which is 83 % of what the full
> central suite catches, before the data reach the central store. The remainder (orphan keys, the product-category
> dependency, payment mismatches) is visible only after integration, because each such error is a relation between
> two services' records. Batch-local uniqueness misses duplicates re-sent in a later batch (0.7 %); a check against
> the service's own loaded history, or a freshness rule on the purchase-to-load lag, catches all of them. Rules
> therefore belong at both points: local rules on load, cross-service rules and the ML tier at rest.

---

## 5. Methodology: four additions

1. **Circularity disclosure (5.2 / 5.4):**
   > The clean reference was produced by removing rows that violate completeness, payment-consistency and
   > timestamp-order conditions found in profiling. The rule baseline checks the same conditions with the same
   > tolerance, so its precision on clean data and its recall on schema violations are high by construction. Two
   > evaluations without this property were therefore added: held-out error types for which no rule was written, and
   > the real anomalies removed during cleaning (where the circularity applies to the rules but not to the ML models).
2. **Held-out anomaly types (5.4.1):** list the six types with one-line causes. State that they were fixed before
   the first run and not tuned afterwards, and that they were chosen by an author who knows the rule suite, so they
   are a probe rather than an unbiased sample.
3. **Feature sets (5.4 / 6.3):** describe `structural`, `base` and `raw`, and say why `raw` exists: to separate what
   the model learns from what the feature engineer encoded.
4. **Tuning protocol (5.7):** ML hyperparameters and the thresholds of the extra rules are both selected on the
   independent seed-0 injection, and a second ML tuning on an Oct-Dec 2017 validation window that never reads 2018
   confirms the choice.

---

## 7. Results: new subsections and tables

| Add as | Content | Table / figure |
|---|---|---|
| 7.x Held-out anomaly types | rules 0.29 vs LOF 0.46 recall on unanticipated errors; per-type pattern | r3, r3b, figure r8 |
| 7.x Feature ablation | structural → base → raw; what survives without domain features | r2, r2b, r2c |
| 7.x Stronger rule baseline | log-scale stats, history key, per-category band, windowed burst rule | r1, r1b |
| 7.x Collective anomalies revisited | strong vs subtle bursts | r4 |
| 7.x Real anomalies | clean vs uncleaned training history | r5, r5b |
| 7.5 extension | scale test; BigQuery ML and the 6.1 M-row rule run in BigQuery | r7, r8, figure r7 |
| 7.5 or 8.2 | on-load (per source service) vs central validation; freshness rule | r9 |
| 5.7 or appendix | tuning without the test period | r6 |

Key sentences for each are in `THESIS_WRITEUP.md` 10.1-10.6.

---

## 8. Discussion: revised points

- **8.1 interpretation**, add:
  - why unit shifts and swapped columns are found by ML (the joint pattern is implausible) and missed by rules (no
    single condition is violated);
  - why "valid but wrong" values are found by neither.
- **8.2 best practice**, revise:
  - Point 3: "avoid global statistical rules on skewed columns" → "if used, apply them on log scale; even then they
    cost more precision than they add".
  - Point 4: add "train the ML tier on rule-clean history". On real anomalies, training on the uncleaned history cuts
    recall from 0.83 to 0.17. This is the strongest operational finding of the review.
  - New point: "check keys against already-loaded history, not only within a batch" (retry duplicates).
  - New point: "write windowed rules for known burst patterns", since they match LOF on strong bursts at much higher
    precision.
  - Point 4 (model choice): add cost at scale as a reason for the autoencoder (LOF fit grows ×140 for ×10 data).
- **8.3 limitations**, add:
  - truly collective anomalies are not solved;
  - real anomalies are labelled by the same conditions the rules check;
  - in-warehouse ML was tested on one seed and rate, with the 26 features BigQuery ML can take.
- **8.4 threats to validity**, add the three biases and how each was tested (see THESIS_WRITEUP 8.4):
  - circular clean reference → held-out types and real anomalies;
  - feature engineering → raw feature set;
  - tuning on the test period → 2017 holdout tuning.

---

## 9. Conclusion: what changes

1. Rules first still holds. Stress tests confirm it, but the rules' precision is partly a construction effect.
2. "ML finds what nobody anticipated" is now directly supported (unit shifts 0.97, swapped values 0.73 vs about 0.01),
   with two limits:
   - part of the main-grid ML result came from domain features;
   - "valid but wrong" values defeat both approaches.
3. Contextual outliers are ML's robust win. Collective ones are not: a windowed rule matches LOF, and subtle bursts
   defeat both.
4. The ML tier only works if trained on rule-clean history.
5. Distributed claim, final wording:
   - rules are portable and scale as SQL;
   - ML requires extraction, and its cost depends on the method;
   - ML also runs inside the warehouse (BigQuery ML), but with lower quality on the same inputs (PR-AUC 0.22 vs
     0.31), so the extract-and-score design is preferred.

---

## Text fixes found during the review (not applied)

**Citations:**
- Wang & Strong is **1996** (JMIS 12(4)), not 1990.
- "Wang & Wang (1996)" is **Wand & Wang (1996)**, CACM 39(11).
- "Chandol (2009)" is **Chandola, Banerjee & Kumar (2009)**, ACM Computing Surveys 41(3).
- "Ehrilnger & Wös" is **Ehrlinger & Wöß (2022)**.
- Gudivada et al. is **Gudivada, Apon & Ding (2017)**, Int. J. Advances in Software 10(1).
- For "(citation - importance)", use Cai & Zhu (2015, Data Science Journal 14) or Batini et al. (2009, ACM Computing
  Surveys 41(3)).
- Sato (2012) is a Google white paper. Add Melnik et al. (2010, PVLDB 3(1), Dremel) as the peer-reviewed source.

**Placeholders and typos:**
- Remove the placeholders "(citation? maybe?)" and "citation needed".
- "Timelessness" (3×) → Timeliness.
- "Completness" → Completeness.

**Wording:**
- "on-premises engine like DuckDB" → "embedded / local engine".
- "during retrieval" (4.4) → "during load".
