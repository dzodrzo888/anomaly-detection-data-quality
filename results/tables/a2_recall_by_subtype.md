### Track A: recall per anomaly subtype at 5% (mean over seeds)

| anomaly_type   | subtype                   |   rules_det |   rules_det+modz |   autoencoder [tuned, clean] |   iforest [tuned, contaminated] |   lof [tuned, clean] |
|:---------------|:--------------------------|------------:|-----------------:|-----------------------------:|--------------------------------:|---------------------:|
| duplicate      | ALL                       |       0.745 |            0.803 |                        0.757 |                           0.215 |                0.76  |
| duplicate      | exact                     |       1     |            1     |                        1     |                           0.276 |                1     |
| duplicate      | near                      |       1     |            1     |                        1     |                           0.297 |                1     |
| duplicate      | rekeyed                   |       0.009 |            0.238 |                        0.055 |                           0.02  |                0.067 |
| duplicate      | retry                     |       0.953 |            0.96  |                        0.953 |                           0.264 |                0.953 |
| missing        | ALL                       |       0.976 |            0.98  |                        0.896 |                           0.53  |                0.876 |
| missing        | mar                       |       1     |            1     |                        1     |                           0.581 |                1     |
| missing        | mcar                      |       1     |            1     |                        1     |                           0.696 |                1     |
| missing        | mnar                      |       1     |            1     |                        1     |                           0.575 |                1     |
| missing        | placeholder               |       0.907 |            0.924 |                        0.602 |                           0.276 |                0.527 |
| outlier        | ALL                       |       0.002 |            0.584 |                        0.482 |                           0.133 |                0.621 |
| outlier        | collective                |       0     |            0.715 |                        0.109 |                           0.036 |                0.357 |
| outlier        | contextual                |       0     |            0.096 |                        0.588 |                           0.025 |                0.618 |
| outlier        | point                     |       0.005 |            0.983 |                        0.752 |                           0.351 |                0.899 |
| schema         | ALL                       |       1     |            1     |                        0.769 |                           0.401 |                0.821 |
| schema         | delivered_before_purchase |       1     |            1     |                        0.6   |                           0.018 |                0.939 |
| schema         | fd_violation              |       1     |            1     |                        0.524 |                           0.363 |                0.56  |
| schema         | invalid_status            |       1     |            1     |                        0.987 |                           0.396 |                0.973 |
| schema         | malformed_id              |       1     |            1     |                        1     |                           0.705 |                1     |
| schema         | malformed_timestamp       |       1     |            1     |                        1     |                           0.677 |                1     |
| schema         | negative_price            |       1     |            1     |                        1     |                           0.856 |                1     |
| schema         | orphan_fk                 |       1     |            1     |                        0.048 |                           0.03  |                0.096 |
| schema         | payment_mismatch          |       1     |            1     |                        1     |                           0.159 |                1     |
