### Track B: drift detection vs paired no-drift control (mean ± sd over seeds)

| reference   | scenario            | method      | attributable_rate   | paired_auc    | delay_weeks    |
|:------------|:--------------------|:------------|:--------------------|:--------------|:---------------|
| fixed       | category_mix_50     | autoencoder | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | category_mix_50     | iforest     | 0.388 ± 0.089       | 1.000 ± 0.000 | 0.600 ± 0.894  |
| fixed       | category_mix_50     | lof         | 0.000 ± 0.000       | 0.941 ± 0.000 | –              |
| fixed       | category_mix_50     | rules_gx    | 0.000 ± 0.000       | 0.571 ± 0.061 | –              |
| fixed       | category_mix_50     | stat_tests  | 0.000 ± 0.000       | 0.824 ± 0.072 | –              |
| fixed       | freight_sudden_25   | autoencoder | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | freight_sudden_25   | iforest     | 0.047 ± 0.026       | 0.753 ± 0.039 | 1.250 ± 1.258  |
| fixed       | freight_sudden_25   | lof         | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | freight_sudden_25   | rules_gx    | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | freight_sudden_25   | stat_tests  | 0.000 ± 0.000       | 0.971 ± 0.000 | –              |
| fixed       | missing_delivery_05 | autoencoder | 0.000 ± 0.000       | 0.988 ± 0.026 | –              |
| fixed       | missing_delivery_05 | iforest     | 0.165 ± 0.128       | 0.918 ± 0.129 | 2.750 ± 4.193  |
| fixed       | missing_delivery_05 | lof         | 0.000 ± 0.000       | 0.941 ± 0.000 | –              |
| fixed       | missing_delivery_05 | rules_gx    | 0.000 ± 0.000       | 0.518 ± 0.016 | –              |
| fixed       | missing_delivery_05 | stat_tests  | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| fixed       | missing_delivery_15 | autoencoder | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | missing_delivery_15 | iforest     | 0.165 ± 0.128       | 0.929 ± 0.128 | 2.750 ± 4.193  |
| fixed       | missing_delivery_15 | lof         | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | missing_delivery_15 | rules_gx    | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | missing_delivery_15 | stat_tests  | 0.000 ± 0.000       | 0.524 ± 0.013 | –              |
| fixed       | price_gradual_50    | autoencoder | 0.000 ± 0.000       | 0.976 ± 0.032 | –              |
| fixed       | price_gradual_50    | iforest     | 0.306 ± 0.077       | 0.988 ± 0.026 | 2.600 ± 3.209  |
| fixed       | price_gradual_50    | lof         | 0.000 ± 0.000       | 0.941 ± 0.000 | –              |
| fixed       | price_gradual_50    | rules_gx    | 0.000 ± 0.000       | 0.735 ± 0.000 | –              |
| fixed       | price_gradual_50    | stat_tests  | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| fixed       | price_sudden_10     | autoencoder | 0.000 ± 0.000       | 0.776 ± 0.128 | –              |
| fixed       | price_sudden_10     | iforest     | 0.176 ± 0.072       | 0.859 ± 0.053 | 2.600 ± 4.722  |
| fixed       | price_sudden_10     | lof         | 0.000 ± 0.000       | 0.647 ± 0.000 | –              |
| fixed       | price_sudden_10     | rules_gx    | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| fixed       | price_sudden_10     | stat_tests  | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| fixed       | price_sudden_25     | autoencoder | 0.000 ± 0.000       | 0.976 ± 0.032 | –              |
| fixed       | price_sudden_25     | iforest     | 0.329 ± 0.089       | 0.941 ± 0.000 | 2.000 ± 3.391  |
| fixed       | price_sudden_25     | lof         | 0.000 ± 0.000       | 0.941 ± 0.000 | –              |
| fixed       | price_sudden_25     | rules_gx    | 0.000 ± 0.000       | 0.559 ± 0.000 | –              |
| fixed       | price_sudden_25     | stat_tests  | 0.000 ± 0.000       | 0.588 ± 0.000 | –              |
| fixed       | price_sudden_50     | autoencoder | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | price_sudden_50     | iforest     | 0.376 ± 0.053       | 0.988 ± 0.026 | 0.800 ± 0.837  |
| fixed       | price_sudden_50     | lof         | 0.000 ± 0.000       | 1.000 ± 0.000 | –              |
| fixed       | price_sudden_50     | rules_gx    | 0.000 ± 0.000       | 0.971 ± 0.000 | –              |
| fixed       | price_sudden_50     | stat_tests  | 0.000 ± 0.000       | 0.706 ± 0.000 | –              |
| rolling     | category_mix_50     | autoencoder | 0.047 ± 0.077       | 0.906 ± 0.053 | 5.500 ± 4.950  |
| rolling     | category_mix_50     | iforest     | 0.118 ± 0.042       | 0.835 ± 0.077 | 1.800 ± 2.168  |
| rolling     | category_mix_50     | lof         | 0.082 ± 0.032       | 0.835 ± 0.097 | 4.000 ± 0.000  |
| rolling     | category_mix_50     | rules_gx    | 0.082 ± 0.032       | 0.718 ± 0.049 | 10.800 ± 1.643 |
| rolling     | category_mix_50     | stat_tests  | 0.118 ± 0.000       | 0.706 ± 0.093 | 0.000 ± 0.000  |
| rolling     | freight_sudden_25   | autoencoder | 0.000 ± 0.000       | 0.835 ± 0.026 | –              |
| rolling     | freight_sudden_25   | iforest     | 0.012 ± 0.026       | 0.588 ± 0.029 | 4.000 ± 0.000  |
| rolling     | freight_sudden_25   | lof         | 0.059 ± 0.000       | 0.824 ± 0.000 | 4.000 ± 0.000  |
| rolling     | freight_sudden_25   | rules_gx    | 0.000 ± 0.000       | 0.706 ± 0.000 | –              |
| rolling     | freight_sudden_25   | stat_tests  | 0.412 ± 0.000       | 0.676 ± 0.000 | 0.000 ± 0.000  |
| rolling     | missing_delivery_05 | autoencoder | 0.012 ± 0.026       | 0.718 ± 0.064 | 2.000 ± 0.000  |
| rolling     | missing_delivery_05 | iforest     | 0.012 ± 0.026       | 0.700 ± 0.070 | 3.000 ± 0.000  |
| rolling     | missing_delivery_05 | lof         | 0.071 ± 0.026       | 0.706 ± 0.059 | 5.000 ± 2.236  |
| rolling     | missing_delivery_05 | rules_gx    | 0.000 ± 0.000       | 0.571 ± 0.026 | –              |
| rolling     | missing_delivery_05 | stat_tests  | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| rolling     | missing_delivery_15 | autoencoder | 0.012 ± 0.026       | 0.800 ± 0.067 | 2.000 ± 0.000  |
| rolling     | missing_delivery_15 | iforest     | 0.012 ± 0.026       | 0.688 ± 0.085 | 3.000 ± 0.000  |
| rolling     | missing_delivery_15 | lof         | 0.082 ± 0.032       | 0.753 ± 0.049 | 4.000 ± 0.000  |
| rolling     | missing_delivery_15 | rules_gx    | 0.012 ± 0.026       | 0.712 ± 0.032 | 15.000 ± 0.000 |
| rolling     | missing_delivery_15 | stat_tests  | 0.071 ± 0.026       | 0.559 ± 0.000 | 0.000 ± 0.000  |
| rolling     | price_gradual_50    | autoencoder | 0.024 ± 0.053       | 0.812 ± 0.140 | 2.000 ± 0.000  |
| rolling     | price_gradual_50    | iforest     | 0.071 ± 0.077       | 0.882 ± 0.000 | 2.333 ± 2.082  |
| rolling     | price_gradual_50    | lof         | 0.118 ± 0.000       | 0.765 ± 0.000 | 4.000 ± 0.000  |
| rolling     | price_gradual_50    | rules_gx    | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| rolling     | price_gradual_50    | stat_tests  | 0.118 ± 0.000       | 0.765 ± 0.000 | 4.000 ± 0.000  |
| rolling     | price_sudden_10     | autoencoder | 0.000 ± 0.000       | 0.765 ± 0.000 | –              |
| rolling     | price_sudden_10     | iforest     | 0.047 ± 0.049       | 0.565 ± 0.053 | 1.333 ± 2.309  |
| rolling     | price_sudden_10     | lof         | 0.059 ± 0.000       | 0.647 ± 0.000 | 4.000 ± 0.000  |
| rolling     | price_sudden_10     | rules_gx    | 0.000 ± 0.000       | 0.500 ± 0.000 | –              |
| rolling     | price_sudden_10     | stat_tests  | 0.059 ± 0.000       | 0.588 ± 0.000 | 0.000 ± 0.000  |
| rolling     | price_sudden_25     | autoencoder | 0.012 ± 0.026       | 0.800 ± 0.032 | 2.000 ± 0.000  |
| rolling     | price_sudden_25     | iforest     | 0.071 ± 0.064       | 0.641 ± 0.044 | 1.750 ± 2.062  |
| rolling     | price_sudden_25     | lof         | 0.059 ± 0.000       | 0.765 ± 0.000 | 4.000 ± 0.000  |
| rolling     | price_sudden_25     | rules_gx    | 0.000 ± 0.000       | 0.529 ± 0.000 | –              |
| rolling     | price_sudden_25     | stat_tests  | 0.176 ± 0.000       | 0.588 ± 0.000 | 0.000 ± 0.000  |
| rolling     | price_sudden_50     | autoencoder | 0.012 ± 0.026       | 0.847 ± 0.053 | 2.000 ± 0.000  |
| rolling     | price_sudden_50     | iforest     | 0.153 ± 0.067       | 0.706 ± 0.021 | 0.200 ± 0.447  |
| rolling     | price_sudden_50     | lof         | 0.059 ± 0.000       | 0.765 ± 0.000 | 4.000 ± 0.000  |
| rolling     | price_sudden_50     | rules_gx    | 0.000 ± 0.000       | 0.588 ± 0.000 | –              |
| rolling     | price_sudden_50     | stat_tests  | 0.235 ± 0.000       | 0.618 ± 0.000 | 0.000 ± 0.000  |
