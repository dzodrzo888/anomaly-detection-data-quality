### Review: representative (tuned) configurations, structural vs raw features, 5 %

| method      | regime       | feature_set   | roc_auc       | pr_auc        | f1            |
|:------------|:-------------|:--------------|:--------------|:--------------|:--------------|
| autoencoder | clean        | structural    | 0.884 ± 0.004 | 0.612 ± 0.018 | 0.498 ± 0.014 |
| autoencoder | clean        | raw           | 0.764 ± 0.005 | 0.480 ± 0.008 | 0.364 ± 0.009 |
| lof         | clean        | structural    | 0.894 ± 0.005 | 0.595 ± 0.012 | 0.405 ± 0.009 |
| lof         | clean        | raw           | 0.767 ± 0.006 | 0.482 ± 0.010 | 0.307 ± 0.008 |
| iforest     | transductive | structural    | 0.838 ± 0.003 | 0.264 ± 0.012 | 0.394 ± 0.017 |
| iforest     | transductive | raw           | 0.690 ± 0.004 | 0.135 ± 0.007 | 0.253 ± 0.013 |
