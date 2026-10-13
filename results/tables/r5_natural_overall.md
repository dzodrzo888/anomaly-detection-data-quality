### Review: the real anomalies removed from Olist (1019 of 61415 rows in 2018)

| label                                         | precision     | recall        | f1            | roc_auc       | pr_auc        |
|:----------------------------------------------|:--------------|:--------------|:--------------|:--------------|:--------------|
| rules_det                                     | 0.704 ± 0.000 | 1.000 ± 0.000 | 0.826 ± 0.000 | –             | –             |
| rules_ext                                     | 0.515 ± 0.000 | 1.000 ± 0.000 | 0.680 ± 0.000 | –             | –             |
| autoencoder [tuned, clean, raw]               | 0.164 ± 0.003 | 0.703 ± 0.002 | 0.267 ± 0.004 | 0.824 ± 0.001 | 0.700 ± 0.000 |
| autoencoder [tuned, clean, structural]        | 0.204 ± 0.006 | 0.829 ± 0.001 | 0.328 ± 0.008 | 0.907 ± 0.003 | 0.815 ± 0.013 |
| autoencoder [tuned, contaminated, raw]        | 0.034 ± 0.013 | 0.120 ± 0.042 | 0.053 ± 0.020 | 0.594 ± 0.059 | 0.037 ± 0.009 |
| autoencoder [tuned, contaminated, structural] | 0.056 ± 0.023 | 0.170 ± 0.072 | 0.084 ± 0.035 | 0.696 ± 0.109 | 0.078 ± 0.023 |
| iforest [tuned, contaminated, raw]            | 0.245 ± 0.014 | 0.599 ± 0.029 | 0.348 ± 0.019 | 0.805 ± 0.005 | 0.231 ± 0.036 |
| iforest [tuned, contaminated, structural]     | 0.232 ± 0.021 | 0.515 ± 0.049 | 0.320 ± 0.029 | 0.868 ± 0.003 | 0.185 ± 0.013 |
| iforest [tuned, transductive, raw]            | 0.221 ± 0.003 | 0.665 ± 0.010 | 0.331 ± 0.005 | 0.809 ± 0.002 | 0.252 ± 0.027 |
| iforest [tuned, transductive, structural]     | 0.223 ± 0.005 | 0.673 ± 0.014 | 0.335 ± 0.007 | 0.875 ± 0.003 | 0.215 ± 0.021 |
| lof [tuned, clean, raw]                       | 0.118 ± 0.000 | 0.711 ± 0.000 | 0.202 ± 0.000 | 0.835 ± 0.000 | 0.702 ± 0.000 |
| lof [tuned, clean, structural]                | 0.128 ± 0.000 | 0.839 ± 0.000 | 0.222 ± 0.000 | 0.919 ± 0.000 | 0.828 ± 0.000 |
| lof [tuned, contaminated, raw]                | 0.029 ± 0.000 | 0.152 ± 0.000 | 0.049 ± 0.000 | 0.469 ± 0.000 | 0.057 ± 0.000 |
| lof [tuned, contaminated, structural]         | 0.036 ± 0.000 | 0.186 ± 0.000 | 0.061 ± 0.000 | 0.459 ± 0.000 | 0.095 ± 0.000 |

Circularity caveat: the clean reference was defined by these same conditions and the rules check them, so rule recall here is high by construction. The ML rows are the informative part. 'contaminated' = trained on the uncleaned 2017 history.
