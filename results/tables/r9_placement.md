### Review: validation on load in the source services vs central validation at rest (5 %, 5 seeds)

| config            | placement          | precision     | recall        | f1            | flag_rate     |
|:------------------|:-------------------|:--------------|:--------------|:--------------|:--------------|
| injection_base    | onload_batch       | 0.786 ± 0.005 | 0.499 ± 0.008 | 0.610 ± 0.006 | 0.032 ± 0.001 |
| injection_base    | onload_batch_fresh | 0.798 ± 0.005 | 0.536 ± 0.008 | 0.641 ± 0.005 | 0.034 ± 0.001 |
| injection_base    | onload_history     | 0.798 ± 0.005 | 0.536 ± 0.008 | 0.641 ± 0.005 | 0.034 ± 0.001 |
| injection_base    | onload_fresh       | 0.798 ± 0.005 | 0.536 ± 0.008 | 0.641 ± 0.005 | 0.034 ± 0.001 |
| injection_base    | central_det        | 0.826 ± 0.004 | 0.642 ± 0.009 | 0.722 ± 0.005 | 0.039 ± 0.001 |
| injection_base    | central_all        | 0.826 ± 0.004 | 0.644 ± 0.009 | 0.724 ± 0.005 | 0.039 ± 0.001 |
| injection_heldout | onload_batch       | 0.764 ± 0.005 | 0.434 ± 0.010 | 0.554 ± 0.009 | 0.029 ± 0.000 |
| injection_heldout | onload_batch_fresh | 0.775 ± 0.005 | 0.462 ± 0.011 | 0.579 ± 0.010 | 0.030 ± 0.000 |
| injection_heldout | onload_history     | 0.774 ± 0.005 | 0.462 ± 0.011 | 0.579 ± 0.010 | 0.030 ± 0.000 |
| injection_heldout | onload_fresh       | 0.775 ± 0.005 | 0.462 ± 0.011 | 0.579 ± 0.010 | 0.030 ± 0.000 |
| injection_heldout | central_det        | 0.800 ± 0.004 | 0.537 ± 0.011 | 0.642 ± 0.009 | 0.034 ± 0.000 |
| injection_heldout | central_all        | 0.800 ± 0.004 | 0.538 ± 0.011 | 0.643 ± 0.009 | 0.034 ± 0.000 |

Recall per subtype:

| config            | anomaly_type   | subtype                   |   onload_batch |   onload_batch_fresh |   onload_history |   onload_fresh |   central_det |   central_all |
|:------------------|:---------------|:--------------------------|---------------:|---------------------:|-----------------:|---------------:|--------------:|--------------:|
| injection_base    | duplicate      | exact                     |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | duplicate      | near                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | duplicate      | rekeyed                   |          0.009 |                0.009 |            0.009 |          0.009 |         0.009 |         0.009 |
| injection_base    | duplicate      | retry                     |          0.007 |                1     |            1     |          1     |         0.953 |         1     |
| injection_base    | missing        | mar                       |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | missing        | mcar                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | missing        | mnar                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | missing        | placeholder               |          0.907 |                0.907 |            0.907 |          0.907 |         0.907 |         0.907 |
| injection_base    | outlier        | collective                |          0     |                0     |            0     |          0     |         0     |         0     |
| injection_base    | outlier        | contextual                |          0     |                0     |            0     |          0     |         0     |         0     |
| injection_base    | outlier        | point                     |          0.005 |                0.005 |            0.005 |          0.005 |         0.005 |         0.005 |
| injection_base    | schema         | delivered_before_purchase |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | schema         | fd_violation              |          0.016 |                0.016 |            0.016 |          0.016 |         1     |         1     |
| injection_base    | schema         | invalid_status            |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | schema         | malformed_id              |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | schema         | malformed_timestamp       |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | schema         | negative_price            |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_base    | schema         | orphan_fk                 |          0.002 |                0.002 |            0.002 |          0.002 |         1     |         1     |
| injection_base    | schema         | payment_mismatch          |          0.004 |                0.004 |            0.004 |          0.004 |         1     |         1     |
| injection_heldout | duplicate      | exact                     |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | duplicate      | near                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | duplicate      | rekeyed                   |          0.01  |                0.01  |            0.01  |          0.01  |         0.01  |         0.01  |
| injection_heldout | duplicate      | retry                     |          0.012 |                1     |            1     |          1     |         0.966 |         1     |
| injection_heldout | missing        | mar                       |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | missing        | mcar                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | missing        | mnar                      |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | missing        | placeholder               |          0.921 |                0.921 |            0.921 |          0.921 |         0.921 |         0.921 |
| injection_heldout | novel          | stale_reference           |          0.012 |                0.012 |            0.012 |          0.012 |         0.012 |         0.012 |
| injection_heldout | novel          | swapped_values            |          0.008 |                0.008 |            0.008 |          0.008 |         0.008 |         0.008 |
| injection_heldout | novel          | timezone_shift            |          0.69  |                0.702 |            0.69  |          0.702 |         0.69  |         0.702 |
| injection_heldout | novel          | truncated_text            |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | novel          | unit_shift                |          0.005 |                0.005 |            0.005 |          0.005 |         0.005 |         0.005 |
| injection_heldout | novel          | upstream_imputation       |          0.008 |                0.008 |            0.008 |          0.008 |         0.008 |         0.008 |
| injection_heldout | outlier        | collective                |          0     |                0     |            0     |          0     |         0     |         0     |
| injection_heldout | outlier        | contextual                |          0     |                0     |            0     |          0     |         0     |         0     |
| injection_heldout | outlier        | point                     |          0.008 |                0.008 |            0.008 |          0.008 |         0.008 |         0.008 |
| injection_heldout | schema         | delivered_before_purchase |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | schema         | fd_violation              |          0.005 |                0.005 |            0.005 |          0.005 |         1     |         1     |
| injection_heldout | schema         | invalid_status            |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | schema         | malformed_id              |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | schema         | malformed_timestamp       |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | schema         | negative_price            |          1     |                1     |            1     |          1     |         1     |         1     |
| injection_heldout | schema         | orphan_fk                 |          0.005 |                0.005 |            0.005 |          0.005 |         1     |         1     |
| injection_heldout | schema         | payment_mismatch          |          0.009 |                0.009 |            0.009 |          0.009 |         1     |         1     |

Where each anomaly can first be caught (share of the subtype's rows, 5 seeds pooled):

| config            | anomaly_type   | subtype                   |   src_orders |   src_payments |   src_catalog |   src_customers |   central only |   not detected |
|:------------------|:---------------|:--------------------------|-------------:|---------------:|--------------:|----------------:|---------------:|---------------:|
| injection_base    | duplicate      | exact                     |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | duplicate      | near                      |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | duplicate      | rekeyed                   |        0     |          0     |         0.009 |           0     |          0     |          0.991 |
| injection_base    | duplicate      | retry                     |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | missing        | mar                       |        0     |          0     |         1     |           0     |          0     |          0     |
| injection_base    | missing        | mcar                      |        0.507 |          0.119 |         0.26  |           0.114 |          0     |          0     |
| injection_base    | missing        | mnar                      |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | missing        | placeholder               |        0.269 |          0.169 |         0.314 |           0.154 |          0     |          0.094 |
| injection_base    | outlier        | collective                |        0     |          0     |         0     |           0     |          0     |          1     |
| injection_base    | outlier        | contextual                |        0     |          0     |         0     |           0     |          0     |          1     |
| injection_base    | outlier        | point                     |        0     |          0     |         0.005 |           0     |          0     |          0.995 |
| injection_base    | schema         | delivered_before_purchase |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | schema         | fd_violation              |        0     |          0     |         0.016 |           0     |          0.984 |          0     |
| injection_base    | schema         | invalid_status            |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | schema         | malformed_id              |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | schema         | malformed_timestamp       |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | schema         | negative_price            |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_base    | schema         | orphan_fk                 |        0     |          0     |         0.002 |           0     |          0.998 |          0     |
| injection_base    | schema         | payment_mismatch          |        0     |          0     |         0.004 |           0     |          0.996 |          0     |
| injection_heldout | duplicate      | exact                     |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | duplicate      | near                      |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | duplicate      | rekeyed                   |        0.003 |          0     |         0.008 |           0     |          0     |          0.99  |
| injection_heldout | duplicate      | retry                     |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | missing        | mar                       |        0     |          0     |         1     |           0     |          0     |          0     |
| injection_heldout | missing        | mcar                      |        0.487 |          0.118 |         0.279 |           0.116 |          0     |          0     |
| injection_heldout | missing        | mnar                      |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | missing        | placeholder               |        0.246 |          0.152 |         0.375 |           0.149 |          0     |          0.079 |
| injection_heldout | novel          | stale_reference           |        0     |          0     |         0.012 |           0     |          0     |          0.988 |
| injection_heldout | novel          | swapped_values            |        0.004 |          0     |         0.004 |           0     |          0     |          0.992 |
| injection_heldout | novel          | timezone_shift            |        0.698 |          0     |         0.004 |           0     |          0     |          0.298 |
| injection_heldout | novel          | truncated_text            |        0     |          0     |         1     |           0     |          0     |          0     |
| injection_heldout | novel          | unit_shift                |        0     |          0     |         0.005 |           0     |          0     |          0.995 |
| injection_heldout | novel          | upstream_imputation       |        0     |          0     |         0.008 |           0     |          0     |          0.992 |
| injection_heldout | outlier        | collective                |        0     |          0     |         0     |           0     |          0     |          1     |
| injection_heldout | outlier        | contextual                |        0     |          0     |         0     |           0     |          0     |          1     |
| injection_heldout | outlier        | point                     |        0     |          0     |         0.008 |           0     |          0     |          0.992 |
| injection_heldout | schema         | delivered_before_purchase |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | schema         | fd_violation              |        0     |          0     |         0.005 |           0     |          0.995 |          0     |
| injection_heldout | schema         | invalid_status            |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | schema         | malformed_id              |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | schema         | malformed_timestamp       |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | schema         | negative_price            |        1     |          0     |         0     |           0     |          0     |          0     |
| injection_heldout | schema         | orphan_fk                 |        0     |          0     |         0.005 |           0     |          0.995 |          0     |
| injection_heldout | schema         | payment_mismatch          |        0     |          0     |         0.008 |           0     |          0.992 |          0     |

All anomalies:

| config            |   src_orders |   src_payments |   src_catalog |   src_customers |   central only |   not detected |
|:------------------|-------------:|---------------:|--------------:|----------------:|---------------:|---------------:|
| injection_base    |        0.403 |          0.018 |         0.098 |           0.017 |          0.108 |          0.356 |
| injection_heldout |        0.318 |          0.011 |         0.122 |           0.011 |          0.076 |          0.462 |

onload_*: each rule runs in the one service that owns all its columns, per weekly batch, with everything loaded before as history; rules needing another service's data run only centrally. `fresh` = purchase-to-load lag inside the clean 2017 range; `hist` = key already loaded in an earlier batch. 'central only' = caught by the central rules (incl. hist and fresh) but by no on-load rule.
