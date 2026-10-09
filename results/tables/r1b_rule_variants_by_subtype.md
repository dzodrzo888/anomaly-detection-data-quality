### Review: recall per subtype of the rule variants at 5 % (mean over seeds)

| anomaly_type   | subtype                   |   rules_det |   rules_det+logz |   rules_det+logmodz |   rules_det+hist |   rules_det+ctx |   rules_det+burst |   rules_ext |
|:---------------|:--------------------------|------------:|-----------------:|--------------------:|-----------------:|----------------:|------------------:|------------:|
| duplicate      | ALL                       |       0.745 |            0.751 |               0.762 |            0.757 |           0.747 |             0.746 |       0.759 |
| duplicate      | exact                     |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| duplicate      | near                      |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| duplicate      | rekeyed                   |       0.009 |            0.03  |               0.074 |            0.009 |           0.014 |             0.011 |       0.016 |
| duplicate      | retry                     |       0.953 |            0.953 |               0.955 |            1     |           0.953 |             0.953 |       1     |
| missing        | ALL                       |       0.976 |            1     |               1     |            0.976 |           0.976 |             0.976 |       0.976 |
| missing        | mar                       |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| missing        | mcar                      |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| missing        | mnar                      |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| missing        | placeholder               |       0.907 |            1     |               1     |            0.907 |           0.907 |             0.907 |       0.907 |
| outlier        | ALL                       |       0.002 |            0.285 |               0.344 |            0.002 |           0.169 |             0.135 |       0.299 |
| outlier        | collective                |       0     |            0.146 |               0.371 |            0     |           0.012 |             0.401 |       0.407 |
| outlier        | contextual                |       0     |            0.009 |               0.023 |            0     |           0.203 |             0.001 |       0.203 |
| outlier        | point                     |       0.005 |            0.734 |               0.67  |            0.005 |           0.295 |             0.005 |       0.295 |
| schema         | ALL                       |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | delivered_before_purchase |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | fd_violation              |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | invalid_status            |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | malformed_id              |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | malformed_timestamp       |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | negative_price            |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | orphan_fk                 |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
| schema         | payment_mismatch          |       1     |            1     |               1     |            1     |           1     |             1     |       1     |
