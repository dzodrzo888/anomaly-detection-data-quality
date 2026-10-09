### Review: hyperparameters selected without touching 2018 (tune.py --holdout)

| model       | regime       | tuned on 2018 seed-0 (original)            | tuned on 2017 holdout                      | same   |
|:------------|:-------------|:-------------------------------------------|:-------------------------------------------|:-------|
| autoencoder | clean        | {'bottleneck': 16, 'hidden': 32}           | {'bottleneck': 16, 'hidden': 32}           | True   |
| autoencoder | contaminated | {'bottleneck': 16, 'hidden': 64}           | {'bottleneck': 16, 'hidden': 64}           | True   |
| autoencoder | transductive | {'bottleneck': 16, 'hidden': 32}           | {'bottleneck': 16, 'hidden': 64}           | False  |
| iforest     | clean        | {'max_samples': 8192, 'n_estimators': 300} | {'max_samples': 8192, 'n_estimators': 100} | False  |
| iforest     | contaminated | {'max_samples': 8192, 'n_estimators': 100} | {'max_samples': 8192, 'n_estimators': 100} | True   |
| iforest     | transductive | {'max_samples': 8192, 'n_estimators': 300} | {'max_samples': 8192, 'n_estimators': 100} | False  |
| lof         | clean        | {'n_neighbors': 50}                        | {'n_neighbors': 20}                        | False  |
| lof         | contaminated | {'n_neighbors': 100}                       | {'n_neighbors': 100}                       | True   |
| lof         | transductive | {'n_neighbors': 100}                       | {'n_neighbors': 100}                       | True   |

Metrics where the selection differs (mean ± sd, 5 seeds):

|   rate | method      | regime       | variant       | roc_auc       | pr_auc        | f1            |
|-------:|:------------|:-------------|:--------------|:--------------|:--------------|:--------------|
|   0.01 | iforest     | clean        | tuned         | 0.651 ± 0.016 | 0.022 ± 0.001 | 0.056 ± 0.005 |
|   0.01 | iforest     | transductive | tuned         | 0.844 ± 0.015 | 0.065 ± 0.004 | 0.168 ± 0.009 |
|   0.01 | lof         | clean        | tuned         | 0.896 ± 0.013 | 0.517 ± 0.028 | 0.131 ± 0.004 |
|   0.01 | autoencoder | transductive | tuned         | 0.874 ± 0.007 | 0.507 ± 0.019 | 0.231 ± 0.008 |
|   0.05 | iforest     | clean        | tuned         | 0.660 ± 0.006 | 0.106 ± 0.005 | 0.162 ± 0.005 |
|   0.05 | iforest     | transductive | tuned         | 0.838 ± 0.003 | 0.264 ± 0.012 | 0.394 ± 0.017 |
|   0.05 | lof         | clean        | tuned         | 0.894 ± 0.005 | 0.595 ± 0.012 | 0.405 ± 0.009 |
|   0.05 | autoencoder | transductive | tuned         | 0.837 ± 0.010 | 0.513 ± 0.016 | 0.489 ± 0.017 |
|   0.1  | iforest     | clean        | tuned         | 0.664 ± 0.003 | 0.199 ± 0.004 | 0.215 ± 0.008 |
|   0.1  | iforest     | transductive | tuned         | 0.828 ± 0.007 | 0.403 ± 0.008 | 0.368 ± 0.015 |
|   0.1  | lof         | clean        | tuned         | 0.891 ± 0.003 | 0.647 ± 0.007 | 0.552 ± 0.004 |
|   0.1  | autoencoder | transductive | tuned         | 0.787 ± 0.010 | 0.475 ± 0.040 | 0.429 ± 0.032 |
|   0.01 | autoencoder | transductive | tuned_holdout | 0.873 ± 0.010 | 0.506 ± 0.053 | 0.225 ± 0.013 |
|   0.01 | iforest     | clean        | tuned_holdout | 0.648 ± 0.013 | 0.022 ± 0.002 | 0.057 ± 0.005 |
|   0.01 | iforest     | transductive | tuned_holdout | 0.838 ± 0.014 | 0.064 ± 0.005 | 0.163 ± 0.010 |
|   0.01 | lof         | clean        | tuned_holdout | 0.892 ± 0.013 | 0.517 ± 0.028 | 0.105 ± 0.002 |
|   0.05 | autoencoder | transductive | tuned_holdout | 0.837 ± 0.015 | 0.499 ± 0.032 | 0.488 ± 0.032 |
|   0.05 | iforest     | clean        | tuned_holdout | 0.658 ± 0.007 | 0.105 ± 0.005 | 0.162 ± 0.006 |
|   0.05 | iforest     | transductive | tuned_holdout | 0.835 ± 0.006 | 0.258 ± 0.015 | 0.375 ± 0.019 |
|   0.05 | lof         | clean        | tuned_holdout | 0.891 ± 0.006 | 0.592 ± 0.012 | 0.356 ± 0.008 |
|   0.1  | autoencoder | transductive | tuned_holdout | 0.815 ± 0.009 | 0.523 ± 0.024 | 0.467 ± 0.026 |
|   0.1  | iforest     | clean        | tuned_holdout | 0.663 ± 0.005 | 0.199 ± 0.006 | 0.215 ± 0.015 |
|   0.1  | iforest     | transductive | tuned_holdout | 0.822 ± 0.008 | 0.400 ± 0.014 | 0.368 ± 0.017 |
|   0.1  | lof         | clean        | tuned_holdout | 0.888 ± 0.003 | 0.643 ± 0.008 | 0.508 ± 0.004 |

LOF [clean]: the holdout selection (k = 20) is the default configuration, already reported in table a1.
