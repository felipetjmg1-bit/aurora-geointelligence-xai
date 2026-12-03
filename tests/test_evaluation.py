from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurora_geointelligence.evaluation import evaluate_cluster_map


def test_evaluation_is_invariant_to_arbitrary_cluster_ids():
    reference = np.array([[1, 1, 2, 2], [1, 1, 2, 2]])
    predicted = np.array([[8, 8, 3, 3], [8, 8, 3, 3]])
    result = evaluate_cluster_map(predicted, reference)

    assert result["overall_accuracy_after_assignment"] == 1.0
    assert result["macro_f1"] == 1.0
    assert result["macro_iou"] == 1.0
    assert result["mapping_predicted_cluster_to_reference_label"] == [
        {"cluster": 3, "reference_label": 2},
        {"cluster": 8, "reference_label": 1},
    ]


def test_evaluation_ignores_reference_nodata_and_nan():
    predicted = np.array([[0, 0], [1, 1]], dtype=float)
    reference = np.array([[5, 5], [9, np.nan]], dtype=float)
    result = evaluate_cluster_map(predicted, reference, ignore_label=9)

    assert result["valid_pixels"] == 2
    assert result["ignored_pixels"] == 2
    assert result["overall_accuracy_after_assignment"] == 1.0


def test_evaluation_rejects_misaligned_or_non_2d_arrays():
    with pytest.raises(ValueError, match="mesma dimensão"):
        evaluate_cluster_map(np.zeros((2, 2)), np.zeros((2, 3)))
    with pytest.raises(ValueError, match="2D"):
        evaluate_cluster_map(np.zeros(4), np.zeros(4))


def test_evaluation_rejects_empty_valid_reference():
    predicted = np.ones((2, 2), dtype=int)
    reference = np.full((2, 2), 255, dtype=int)
    with pytest.raises(ValueError, match="Não há pixels válidos"):
        evaluate_cluster_map(predicted, reference, ignore_label=255)


def test_evaluation_reports_unmatched_clusters_when_clusters_exceed_classes():
    reference = np.array([[1, 1, 2, 2]])
    predicted = np.array([[10, 11, 20, 21]])
    result = evaluate_cluster_map(predicted, reference)

    assert result["predicted_cluster_count"] == 4
    assert result["reference_class_count"] == 2
    assert result["unmatched_cluster_pixels"] == 2
    assert result["overall_accuracy_after_assignment"] == 0.5
