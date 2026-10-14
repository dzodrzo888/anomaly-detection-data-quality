"""Anomaly detectors (Section 3.2). Common interface: fit(X_train) then score(X) -> higher = more anomalous.

The detectors need no labels. Fitted on clean history they are used semi-supervised (novelty detection, the
`clean` regime); fitted on contaminated or test data they are used unsupervised (Chandola et al., 2009).
"""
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


def training_scores(model, X):
    """Scores of the training rows, for setting the threshold (Decision D8).

    For LOF in novelty mode, score(X_train) is biased: every training row is its own nearest neighbour, which
    makes training rows look denser than new rows (scikit-learn warns about this). LOF therefore returns the
    proper in-sample LOF values it computed during fit; the other detectors simply score X.
    """
    scores = getattr(model, "train_scores_", None)
    return scores if scores is not None else model.score(X)
