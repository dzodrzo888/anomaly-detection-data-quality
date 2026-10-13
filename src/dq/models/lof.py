"""Local Outlier Factor (Breunig et al., 2000), Section 3.2.2.

novelty=True: neighbourhoods are learned on the training period and test rows are scored against them,
which matches monitoring (fit on the past, check the present). Default k = 20.
"""
from __future__ import annotations

import numpy as np
from sklearn.neighbors import LocalOutlierFactor


class LOFDetector:
    def __init__(self, seed: int, n_neighbors: int = 20, max_train: int | None = None):
        self.seed = seed
        self.max_train = max_train
        self.model = LocalOutlierFactor(n_neighbors=n_neighbors, novelty=True, n_jobs=-1)

    def fit(self, X: np.ndarray) -> "LOFDetector":
        if self.max_train and len(X) > self.max_train:   # LOF is quadratic; optional subsample
            idx = np.random.default_rng(self.seed).choice(len(X), self.max_train, replace=False)
            X = X[idx]
        self.model.fit(X)
        # in-sample LOF of the training rows (each row excluded from its own neighbourhood); see training_scores
        self.train_scores_ = -self.model.negative_outlier_factor_
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        return -self.model.score_samples(X)   # = LOF value; ~1 for inliers, >1 for outliers
