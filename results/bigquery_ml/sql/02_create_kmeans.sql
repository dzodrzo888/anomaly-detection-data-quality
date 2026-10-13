CREATE OR REPLACE MODEL `anomally-detection-510612.dq_thesis`.kmeans_clean
OPTIONS (model_type = 'KMEANS', num_clusters = 8, kmeans_init_method = 'KMEANS++', standardize_features = TRUE)
AS SELECT * FROM `anomally-detection-510612.dq_thesis`.ml_train_features
