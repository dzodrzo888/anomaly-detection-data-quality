### Track A: runtime and peak Python memory per run (60k test rows)

| label                               |   seconds |   peak_mb |
|:------------------------------------|----------:|----------:|
| autoencoder [default, clean]        |      9.8  |     87.31 |
| autoencoder [default, contaminated] |      9.69 |     87.39 |
| autoencoder [default, transductive] |     11.55 |     89.98 |
| autoencoder [tuned, clean]          |      9.2  |     87.26 |
| autoencoder [tuned, contaminated]   |      9.81 |     87.38 |
| autoencoder [tuned, transductive]   |     10.96 |     89.99 |
| iforest [default, clean]            |      7.3  |     87.25 |
| iforest [default, contaminated]     |      7.52 |     87.35 |
| iforest [default, transductive]     |      8.49 |     89.97 |
| iforest [tuned, clean]              |      9.35 |     87.32 |
| iforest [tuned, contaminated]       |      7.47 |     87.39 |
| iforest [tuned, transductive]       |     10    |     89.98 |
| lof [default, clean]                |      9.41 |     87.33 |
| lof [default, contaminated]         |      9.73 |     87.34 |
| lof [default, transductive]         |      9.69 |     89.99 |
| lof [tuned, clean]                  |      9.56 |    116.97 |
| lof [tuned, contaminated]           |     10.15 |    196.61 |
| lof [tuned, transductive]           |      9.94 |    235.64 |
| rules_det                           |     20.52 |    nan    |
| rules_det+burst                     |     20.52 |    nan    |
| rules_det+ctx                       |     20.52 |    nan    |
| rules_det+hist                      |     20.52 |    nan    |
| rules_det+iqr                       |     20.52 |    nan    |
| rules_det+logiqr                    |     20.52 |    nan    |
| rules_det+logmodz                   |     20.52 |    nan    |
| rules_det+logz                      |     20.52 |    nan    |
| rules_det+modz                      |     20.52 |    nan    |
| rules_det+zscore                    |     20.52 |    nan    |
| rules_ext                           |     20.52 |    nan    |
| rules_ext+logmodz                   |     20.52 |    nan    |
