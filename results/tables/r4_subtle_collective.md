### Review: subtle collective outliers (freight x1.2-1.5 in bursts of 25), 5 %

| method                                    |   collective recall (mean) |    sd |   recall with strong bursts (x1.8-2.6, main grid) |
|:------------------------------------------|---------------------------:|------:|--------------------------------------------------:|
| rules_det                                 |                      0     | 0     |                                             0     |
| rules_det+modz                            |                      0.347 | 0.055 |                                             0.715 |
| rules_det+logmodz                         |                      0.153 | 0.012 |                                             0.371 |
| rules_det+burst                           |                      0.004 | 0.009 |                                             0.401 |
| rules_ext                                 |                      0.016 | 0.019 |                                             0.407 |
| autoencoder [tuned, clean, raw]           |                      0.069 | 0.03  |                                             0.094 |
| autoencoder [tuned, clean, structural]    |                      0.076 | 0.016 |                                             0.109 |
| iforest [tuned, contaminated, raw]        |                      0.054 | 0.014 |                                             0.061 |
| iforest [tuned, contaminated, structural] |                      0.032 | 0.014 |                                             0.036 |
| iforest [tuned, transductive, raw]        |                      0.054 | 0.013 |                                             0.064 |
| iforest [tuned, transductive, structural] |                      0.034 | 0.012 |                                             0.042 |
| lof [tuned, clean, raw]                   |                      0.104 | 0.02  |                                             0.237 |
| lof [tuned, clean, structural]            |                      0.177 | 0.038 |                                             0.357 |
