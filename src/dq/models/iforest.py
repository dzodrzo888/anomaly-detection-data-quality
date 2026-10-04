"""Isolation Forest (Liu et al., 2008), Section 3.2.1. Defaults: 100 trees, psi = 256 (the paper's values)."""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest


class IsolationForestDetector:
    def __init__(self, seed: int, n_estimators: int = 100, max_samples: int | str = 256, max_features: float = 1.0):
        self.model = IsolationForest(n_estimators=n_estimators, max_samples=max_samples, max_features=max_features,
                                     random_state=seed, n_jobs=-1)

    def fit(self, X: np.ndarray) -> "IsolationForestDetector":
        self.model.fit(X)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        # score_samples returns -s(x, psi); negate so higher = more anomalous (s in [0, 1])
        return -self.model.score_samples(X)
