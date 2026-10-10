### Review: held-out anomaly types included (5 %, 30 % of anomalies are held-out types)

| label                                     | precision     | recall        | f1            | pr_auc        |
|:------------------------------------------|:--------------|:--------------|:--------------|:--------------|
| rules_det                                 | 0.800 ± 0.004 | 0.537 ± 0.011 | 0.642 ± 0.009 | –             |
| rules_det+logz                            | 0.465 ± 0.003 | 0.657 ± 0.009 | 0.544 ± 0.004 | –             |
| rules_det+logmodz                         | 0.309 ± 0.003 | 0.685 ± 0.010 | 0.426 ± 0.005 | –             |
| rules_det+hist                            | 0.800 ± 0.004 | 0.538 ± 0.011 | 0.643 ± 0.009 | –             |
| rules_det+ctx                             | 0.666 ± 0.004 | 0.579 ± 0.013 | 0.620 ± 0.009 | –             |
| rules_det+burst                           | 0.795 ± 0.003 | 0.570 ± 0.006 | 0.664 ± 0.005 | –             |
| rules_ext                                 | 0.670 ± 0.003 | 0.613 ± 0.008 | 0.640 ± 0.005 | –             |
| autoencoder [tuned, clean, raw]           | 0.271 ± 0.009 | 0.421 ± 0.011 | 0.330 ± 0.010 | 0.424 ± 0.010 |
| autoencoder [tuned, clean, structural]    | 0.360 ± 0.011 | 0.617 ± 0.014 | 0.454 ± 0.012 | 0.545 ± 0.015 |
| iforest [tuned, contaminated, raw]        | 0.204 ± 0.015 | 0.207 ± 0.017 | 0.205 ± 0.016 | 0.119 ± 0.006 |
| iforest [tuned, contaminated, structural] | 0.365 ± 0.033 | 0.307 ± 0.028 | 0.334 ± 0.030 | 0.235 ± 0.021 |
| iforest [tuned, transductive, raw]        | 0.216 ± 0.003 | 0.214 ± 0.004 | 0.215 ± 0.004 | 0.118 ± 0.003 |
| iforest [tuned, transductive, structural] | 0.378 ± 0.011 | 0.375 ± 0.011 | 0.376 ± 0.011 | 0.234 ± 0.009 |
| lof [tuned, clean, raw]                   | 0.209 ± 0.004 | 0.480 ± 0.012 | 0.291 ± 0.006 | 0.442 ± 0.011 |
| lof [tuned, clean, structural]            | 0.255 ± 0.004 | 0.680 ± 0.014 | 0.370 ± 0.006 | 0.535 ± 0.008 |
