SELECT _row_id, is_anomaly, mean_squared_error
FROM ML.DETECT_ANOMALIES(MODEL `anomally-detection-510612.dq_thesis`.ae_clean, STRUCT(0.05 AS contamination),
                         TABLE `anomally-detection-510612.dq_thesis`.ml_test_features)
ORDER BY _row_id
