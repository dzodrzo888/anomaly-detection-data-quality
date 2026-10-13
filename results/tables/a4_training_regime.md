### Track A: training regime ablation at 5%

| method      | variant   | regime       | roc_auc       | pr_auc        | f1            |
|:------------|:----------|:-------------|:--------------|:--------------|:--------------|
| autoencoder | default   | clean        | 0.896 ± 0.010 | 0.611 ± 0.014 | 0.476 ± 0.009 |
| autoencoder | default   | contaminated | 0.851 ± 0.005 | 0.483 ± 0.023 | 0.477 ± 0.014 |
| autoencoder | default   | transductive | 0.852 ± 0.005 | 0.464 ± 0.021 | 0.473 ± 0.011 |
| autoencoder | tuned     | clean        | 0.884 ± 0.004 | 0.612 ± 0.018 | 0.498 ± 0.014 |
| autoencoder | tuned     | contaminated | 0.852 ± 0.007 | 0.524 ± 0.026 | 0.505 ± 0.023 |
| autoencoder | tuned     | transductive | 0.837 ± 0.010 | 0.513 ± 0.016 | 0.489 ± 0.017 |
| iforest     | default   | clean        | 0.620 ± 0.006 | 0.077 ± 0.003 | 0.097 ± 0.012 |
| iforest     | default   | contaminated | 0.715 ± 0.007 | 0.103 ± 0.006 | 0.116 ± 0.016 |
| iforest     | default   | transductive | 0.716 ± 0.011 | 0.101 ± 0.006 | 0.116 ± 0.010 |
| iforest     | tuned     | clean        | 0.660 ± 0.006 | 0.106 ± 0.005 | 0.162 ± 0.005 |
| iforest     | tuned     | contaminated | 0.831 ± 0.007 | 0.265 ± 0.017 | 0.351 ± 0.022 |
| iforest     | tuned     | transductive | 0.838 ± 0.003 | 0.264 ± 0.012 | 0.394 ± 0.017 |
| lof         | default   | clean        | 0.891 ± 0.006 | 0.592 ± 0.012 | 0.380 ± 0.008 |
| lof         | default   | contaminated | 0.561 ± 0.011 | 0.153 ± 0.023 | 0.164 ± 0.009 |
| lof         | default   | transductive | 0.550 ± 0.008 | 0.142 ± 0.004 | 0.185 ± 0.006 |
| lof         | tuned     | clean        | 0.894 ± 0.005 | 0.595 ± 0.012 | 0.414 ± 0.009 |
| lof         | tuned     | contaminated | 0.692 ± 0.018 | 0.360 ± 0.025 | 0.324 ± 0.017 |
| lof         | tuned     | transductive | 0.649 ± 0.012 | 0.303 ± 0.009 | 0.305 ± 0.012 |
