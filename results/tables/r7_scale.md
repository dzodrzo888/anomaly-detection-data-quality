### Review: scaling on one machine (DuckDB SQL vs Great Expectations vs ML)

| engine                    |   factor |    rows |   flagged |   flagged_equals_k_times_1x |   seconds_median_of_3 |   rows_per_second |
|:--------------------------|---------:|--------:|----------:|----------------------------:|----------------------:|------------------:|
| duckdb_sql                |        1 |   60862 |      2369 |                           1 |                 0.113 |            540514 |
| duckdb_sql                |       10 |  608620 |     23690 |                           1 |                 0.282 |           2157163 |
| duckdb_sql                |       50 | 3043100 |    118450 |                           1 |                 1.332 |           2284494 |
| duckdb_sql                |      100 | 6086200 |    236900 |                           1 |                 2.688 |           2264119 |
| great_expectations_pandas |        1 |   60862 |      2369 |                         nan |                21.311 |              2856 |
| great_expectations_pandas |        5 |  304310 |     11845 |                         nan |                32.428 |              9384 |

ML detectors (fit on n jittered training rows, score the 10x test set):

| model       |   train_rows |   fit_seconds |   score_rows |   score_seconds |   feature_seconds_for_score_rows |
|:------------|-------------:|--------------:|-------------:|----------------:|---------------------------------:|
| iforest     |        50000 |          0.34 |       608620 |            3.54 |                              1.3 |
| lof         |        50000 |          1.55 |       608620 |           17.36 |                              1.3 |
| autoencoder |        50000 |          1.91 |       608620 |            0.11 |                              1.3 |
| iforest     |       200000 |          0.79 |       608620 |            3.66 |                              1.3 |
| lof         |       200000 |         23.84 |       608620 |           78.14 |                              1.3 |
| autoencoder |       200000 |          3.85 |       608620 |            0.22 |                              1.3 |
| iforest     |       500000 |          2.04 |       608620 |            5.68 |                              1.3 |
| lof         |       500000 |        215.19 |       608620 |          220.23 |                              1.3 |
| autoencoder |       500000 |          4.87 |       608620 |            0.24 |                              1.3 |

Rules: flagged rows scale exactly with the replication factor (checked), so the SQL is correct at every size.
