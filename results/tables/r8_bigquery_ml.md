### Review: BigQuery ML vs the local autoencoder (5 %, seed 1) and the rules at 10x / 100x in BigQuery

| engine          | model                     |   n_features |   precision |   recall |    f1 |   flag_rate |   roc_auc |   pr_auc |   spearman_vs_local |   flag_agreement_vs_local |
|:----------------|:--------------------------|-------------:|------------:|---------:|------:|------------:|----------:|---------:|--------------------:|--------------------------:|
| local (PyTorch) | autoencoder, same columns |           26 |       0.262 |    0.345 | 0.298 |       0.065 |     0.729 |    0.313 |             nan     |                   nan     |
| local (PyTorch) | autoencoder, all features |           58 |       0.384 |    0.714 | 0.499 |       0.091 |     0.884 |    0.602 |             nan     |                   nan     |
| BigQuery ML     | autoencoder               |           26 |       0.201 |    0.27  | 0.231 |       0.066 |     0.658 |    0.218 |               0.374 |                     0.922 |
| BigQuery ML     | kmeans                    |           26 |       0.192 |    0.288 | 0.231 |       0.074 |     0.669 |    0.208 |             nan     |                   nan     |

Recall per subtype:

| anomaly_type   | subtype                   |   bigquery: autoencoder |   bigquery: kmeans |   local: autoencoder, all features |   local: autoencoder, same columns |
|:---------------|:--------------------------|------------------------:|-------------------:|-----------------------------------:|-----------------------------------:|
| duplicate      | exact                     |                   0.034 |              0.112 |                              1     |                              0.026 |
| duplicate      | near                      |                   0.083 |              0.083 |                              1     |                              0.083 |
| duplicate      | rekeyed                   |                   0.087 |              0.052 |                              0.061 |                              0.061 |
| duplicate      | retry                     |                   0.044 |              0.061 |                              0.956 |                              0.026 |
| missing        | mar                       |                   0.046 |              0.064 |                              1     |                              0.092 |
| missing        | mcar                      |                   0.102 |              0.081 |                              1     |                              0.124 |
| missing        | mnar                      |                   0.037 |              0.064 |                              1     |                              0.171 |
| missing        | placeholder               |                   0.562 |              0.552 |                              0.632 |                              0.552 |
| outlier        | collective                |                   0.04  |              0.109 |                              0.113 |                              0.091 |
| outlier        | contextual                |                   0.107 |              0.272 |                              0.596 |                              0.587 |
| outlier        | point                     |                   0.582 |              0.729 |                              0.716 |                              0.685 |
| schema         | delivered_before_purchase |                   0.575 |              0.381 |                              0.655 |                              0.504 |
| schema         | fd_violation              |                   0.112 |              0.103 |                              0.495 |                              0.131 |
| schema         | invalid_status            |                   1     |              0.971 |                              0.971 |                              0.971 |
| schema         | malformed_id              |                   0.083 |              0.041 |                              1     |                              0.033 |
| schema         | malformed_timestamp       |                   0.029 |              0.01  |                              1     |                              0.135 |
| schema         | negative_price            |                   1     |              1     |                              1     |                              1     |
| schema         | orphan_fk                 |                   0.043 |              0.026 |                              0.026 |                              0.017 |
| schema         | payment_mismatch          |                   1     |              0.664 |                              1     |                              1     |

Rule SQL on replicated data inside BigQuery:

|   factor |   n_rows |   flagged_bigquery |   flagged_expected | identical   |
|---------:|---------:|-------------------:|-------------------:|:------------|
|       10 |   608620 |              23690 |              23690 | True        |
|      100 |  6086200 |             236900 |             236900 | True        |

BigQuery jobs (uncached):

| job                      |   seconds |   GB processed |          slot_ms |
|:-------------------------|----------:|---------------:|-----------------:|
| upload_ml_train_features |     4.14  |          0     |    nan           |
| upload_ml_test_features  |     7.87  |          0     |    nan           |
| 01_create_autoencoder    |  1032.65  |         25.77  |      1.47555e+07 |
| 02_create_kmeans         |    32.555 |          0.01  | 197288           |
| 03_detect_autoencoder    |     1.525 |          0.014 |   1975           |
| 04_detect_kmeans         |     0.817 |          0.013 |  10709           |
| 05_training_info         |     0.125 |          0     |      4           |
| 06_create_scaled_10      |     4.951 |          0.026 |  17350           |
| 07_create_scaled_100     |    12.28  |          0.026 | 107260           |
| 08_rules_scaled_10       |     0.772 |          0.252 |   2443           |
| 09_rules_scaled_100      |     1.295 |          2.462 | 125547           |

Both engines use the 26 features that vary in clean training (BigQuery ML standardises every column; constant columns cannot be passed). The all-feature local model is the main-grid configuration, for context. First attempt with a variance floor on constant columns: results/bigquery_ml/attempt1_variance_floor/.
