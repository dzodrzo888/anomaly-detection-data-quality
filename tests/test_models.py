"""Threshold reference scores of the detectors (Decision D8)."""
from __future__ import annotations

import numpy as np

from dq.models import make_model, training_scores


def test_lof_threshold_uses_in_sample_lof_not_self_neighbour_scores():
    X = np.random.default_rng(0).normal(size=(500, 4)).astype(np.float32)
    lof = make_model("lof", 0, n_neighbors=20).fit(X)
    ref = training_scores(lof, X)
    assert np.allclose(ref, -lof.model.negative_outlier_factor_)
    # scoring the training rows again counts each row as its own neighbour -> systematically lower LOF
    assert np.mean(lof.score(X)) < np.mean(ref)


def test_other_detectors_score_training_rows_directly():
    X = np.random.default_rng(0).normal(size=(300, 4)).astype(np.float32)
    for name, params in [("iforest", {"max_samples": 128}), ("autoencoder", {"epochs": 2})]:
        m = make_model(name, 0, **params).fit(X)
        assert np.allclose(training_scores(m, X), m.score(X))
