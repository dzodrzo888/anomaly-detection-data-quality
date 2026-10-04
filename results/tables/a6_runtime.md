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
| lof [default, clean]                |     10.6  |     87.27 |
| lof [default, contaminated]         |     11.09 |     87.33 |
| lof [default, transductive]         |      9.72 |     89.99 |
| lof [tuned, clean]                  |     11.15 |    116.98 |
| lof [tuned, contaminated]           |     11.8  |    196.6  |
| lof [tuned, transductive]           |      9.91 |    235.63 |
| rules_det                           |     18.27 |    nan    |
| rules_det+iqr                       |     18.27 |    nan    |
| rules_det+modz                      |     18.27 |    nan    |
| rules_det+zscore                    |     18.27 |    nan    |
