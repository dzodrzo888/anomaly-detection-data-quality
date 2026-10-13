CREATE OR REPLACE MODEL `anomally-detection-510612.dq_thesis`.ae_clean
OPTIONS (model_type = 'AUTOENCODER', activation_fn = 'RELU', hidden_units = [32, 16, 32],
         batch_size = 512, learn_rate = 0.001, optimizer = 'ADAM', max_iterations = 40, early_stop = FALSE)
AS SELECT * FROM `anomally-detection-510612.dq_thesis`.ml_train_features
