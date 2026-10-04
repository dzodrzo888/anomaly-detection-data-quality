# Natural quality issues in the Olist source data (Phase 2)

Found by profiling the four source services in DuckDB (`python -m dq.ingest`, queries in `notebooks/01_profiling.ipynb`).
The removals are applied by `sql/duckdb/clean_reference.sql`; counts are central-table rows (one per order item).

| # | Issue | Evidence (source level) | Rows removed | Dimension |
|---|-------|-------------------------|-------------:|-----------|
| 1 | Product without category | 610 products with NULL `product_category_name` | 1,601 | Completeness |
| 2 | Sparse periods (2016, Sep-Oct 2018) | 329 orders in 2016, 20 after Aug 2018 | 371 | Timeliness |
| 3 | Payment total differs from items + freight by > 1 BRL | 249 orders (vouchers, partial payments) | 263 | Consistency |
| 4 | Impossible timestamp order | 166 carrier-before-purchase, 23 delivered-before-carrier | 229 | Consistency |
| 5 | Status `delivered` but delivery/approval date missing | 8 + 14 orders | 23 | Completeness / Consistency |
| 6 | Missing or zero product weight / dimensions | 2 NULL, 4 zero weight | 9 | Completeness / Validity |
| 7 | Payment type `not_defined`, credit card with 0 installments | 3 + 2 payments | 3 | Validity |
| 8 | Order without any payment record | 1 order | (inside #1-#3) | Completeness (referential) |
| - | Two categories missing from the translation table | `pc_gamer`, `portateis_cozinha_...` (13 products) | 0, mapped manually | Consistency |

Total: 112,650 central rows, 2,499 removed (2.2 %), **110,151 rows** in the clean reference.

## Kept on purpose (legitimate nulls)
Orders that were never delivered (`shipped`, `canceled`, `unavailable`, `invoiced`, `processing`) have NULL
`delivered_customer_ts` (2.1 % of clean rows) and NULL `delivered_carrier_ts` (1.0 %). These are correct and stay in the
reference; a naive not-null rule on these columns would raise false alarms.

## Other observations relevant to method choice
- `price` is heavily right-skewed (median 75, p99 890, max 6,735 BRL); `freight_value` skewness 5.6. A plain z-score
  assumes normality and will behave poorly; IQR on raw values will over-flag the long tail (Section 3.1.2).
- `freight_value = 0` occurs naturally (383 items, free shipping), so a placeholder `0` in freight is indistinguishable
  from a legitimate value.
- Functional dependency `product_id -> product_category` holds without exception in the clean data.
- No orphan keys exist across the source services, so all referential violations in the experiments are injected.

**Caveat for the thesis:** "clean" means clean as far as profiling can tell; residual natural anomalies may remain
and count as false positives for every method equally.
