from __future__ import annotations
import numpy as np
import pytest
from aurora_geointelligence.model_validation import evaluate_spatial_classifier

def test_spatial_classifier_keeps_blocks_disjoint_and_reports_metrics():
    rng = np.random.default_rng(7)
    groups = np.repeat(np.arange(12), 20)
    signal = np.repeat(np.arange(12) % 2, 20).astype(np.float32)
    x = np.column_stack([signal + rng.normal(0, 0.08, len(signal)), rng.normal(size=len(signal))])
    y = signal.astype(int)
    report = evaluate_spatial_classifier(x, y, groups, test_size=0.25, n_estimators=30, n_repeats=2)
    assert report["split"]["spatial_group_overlap"] is False
    assert report["metrics"]["macro_f1"] > 0.8
    assert len(report["permutation_diagnostics"]["features"]) == 2

def test_spatial_classifier_rejects_invalid_shapes_and_groups():
    x = np.ones((12, 2), dtype=np.float32)
    y = np.array([0, 1] * 6)
    groups = np.repeat(np.arange(4), 3)
    with pytest.raises(ValueError, match="matriz 2D"):
        evaluate_spatial_classifier(x.ravel(), y, groups)
    with pytest.raises(ValueError, match="blocos espaciais"):
        evaluate_spatial_classifier(x, y, np.zeros(12, dtype=int))

def test_spatial_classifier_rejects_nonfinite_features():
    x = np.ones((12, 2), dtype=np.float32)
    x[0, 0] = np.nan
    y = np.array([0, 1] * 6)
    groups = np.repeat(np.arange(4), 3)
    with pytest.raises(ValueError, match="NaN ou infinito"):
        evaluate_spatial_classifier(x, y, groups)
