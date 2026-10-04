"""Unsupervised detectors (Section 3.2). Common interface: fit(X_train) then score(X) -> higher = more anomalous."""
from __future__ import annotations

from dq.models.autoencoder import AutoencoderDetector
from dq.models.iforest import IsolationForestDetector
from dq.models.lof import LOFDetector

MODELS = {
    "iforest": IsolationForestDetector,
    "lof": LOFDetector,
    "autoencoder": AutoencoderDetector,
}


def make_model(name: str, seed: int, **params):
    return MODELS[name](seed=seed, **params)
