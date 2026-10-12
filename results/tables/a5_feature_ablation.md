### Track A: structural features ablation (default hyperparameters)

| method      | regime       | feature_set   | roc_auc       | pr_auc        | f1            |
|:------------|:-------------|:--------------|:--------------|:--------------|:--------------|
| autoencoder | clean        | base          | 0.819 ± 0.006 | 0.543 ± 0.011 | 0.407 ± 0.011 |
| autoencoder | clean        | structural    | 0.896 ± 0.010 | 0.611 ± 0.014 | 0.476 ± 0.009 |
| autoencoder | contaminated | base          | 0.789 ± 0.009 | 0.395 ± 0.031 | 0.396 ± 0.026 |
| autoencoder | contaminated | structural    | 0.851 ± 0.005 | 0.483 ± 0.023 | 0.477 ± 0.014 |
| autoencoder | transductive | base          | 0.789 ± 0.003 | 0.393 ± 0.017 | 0.404 ± 0.009 |
| autoencoder | transductive | structural    | 0.852 ± 0.005 | 0.464 ± 0.021 | 0.473 ± 0.011 |
| iforest     | clean        | base          | 0.617 ± 0.004 | 0.075 ± 0.005 | 0.088 ± 0.015 |
| iforest     | clean        | structural    | 0.620 ± 0.006 | 0.077 ± 0.003 | 0.097 ± 0.012 |
| iforest     | contaminated | base          | 0.665 ± 0.006 | 0.087 ± 0.005 | 0.098 ± 0.014 |
| iforest     | contaminated | structural    | 0.715 ± 0.007 | 0.103 ± 0.006 | 0.116 ± 0.016 |
| iforest     | transductive | base          | 0.659 ± 0.012 | 0.083 ± 0.007 | 0.097 ± 0.012 |
| iforest     | transductive | structural    | 0.716 ± 0.011 | 0.101 ± 0.006 | 0.116 ± 0.010 |
| lof         | clean        | base          | 0.810 ± 0.007 | 0.556 ± 0.014 | 0.327 ± 0.010 |
| lof         | clean        | structural    | 0.891 ± 0.006 | 0.592 ± 0.012 | 0.380 ± 0.008 |
| lof         | contaminated | base          | 0.569 ± 0.007 | 0.140 ± 0.011 | 0.156 ± 0.007 |
| lof         | contaminated | structural    | 0.561 ± 0.011 | 0.153 ± 0.023 | 0.164 ± 0.009 |
| lof         | transductive | base          | 0.563 ± 0.007 | 0.138 ± 0.006 | 0.173 ± 0.008 |
| lof         | transductive | structural    | 0.550 ± 0.008 | 0.142 ± 0.004 | 0.185 ± 0.006 |
