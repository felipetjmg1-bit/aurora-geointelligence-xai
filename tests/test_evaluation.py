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

def test_windowed_geotiff_evaluation_matches_array_metrics(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from aurora_geointelligence.evaluation import evaluate_cluster_rasters

    profile = {
        "driver": "GTiff", "height": 4, "width": 4, "count": 1,
        "dtype": "uint8", "crs": "EPSG:4326",
        "transform": from_origin(-45, -19, 0.0001, 0.0001),
        "nodata": 255, "tiled": True, "blockxsize": 16, "blockysize": 16,
    }
    predicted = np.array([[7, 7, 2, 2], [7, 7, 2, 2], [7, 2, 2, 2], [7, 2, 2, 2]], dtype=np.uint8)
    reference = np.array([[10, 10, 20, 20], [10, 10, 20, 20], [10, 20, 20, 20], [10, 20, 20, 20]], dtype=np.uint8)
    p_path, r_path = tmp_path / "pred.tif", tmp_path / "ref.tif"
    for path, values in ((p_path, predicted), (r_path, reference)):
        with rasterio.open(path, "w", **profile) as dst:
            dst.write(values, 1)

    result = evaluate_cluster_rasters(str(p_path), str(r_path))
    expected = evaluate_cluster_map(predicted, reference)
    assert result["evaluation_mode"] == "windowed_geotiff"
    assert result["overall_accuracy_after_assignment"] == expected["overall_accuracy_after_assignment"]
    assert result["macro_f1"] == expected["macro_f1"]
    assert result["macro_iou"] == expected["macro_iou"]


def test_windowed_geotiff_evaluation_rejects_grid_mismatch(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from aurora_geointelligence.evaluation import evaluate_cluster_rasters

    profile = {
        "driver": "GTiff", "height": 2, "width": 2, "count": 1,
        "dtype": "uint8", "crs": "EPSG:4326",
        "transform": from_origin(0, 2, 1, 1),
    }
    p_path, r_path = tmp_path / "pred.tif", tmp_path / "ref.tif"
    with rasterio.open(p_path, "w", **profile) as dst:
        dst.write(np.array([[1, 1], [2, 2]], dtype=np.uint8), 1)
    shifted = dict(profile)
    shifted["transform"] = from_origin(0.1, 2, 1, 1)
    with rasterio.open(r_path, "w", **shifted) as dst:
        dst.write(np.array([[10, 10], [20, 20]], dtype=np.uint8), 1)

    with pytest.raises(ValueError, match="CRS ou transformação"):
        evaluate_cluster_rasters(str(p_path), str(r_path))



def test_evaluation_excludes_nan_inside_object_arrays():
    predicted = np.array([[1, 1], [2, 2]], dtype=object)
    reference = np.array([[10, 10], [20, np.nan]], dtype=object)

    result = evaluate_cluster_map(predicted, reference)

    assert result["valid_pixels"] == 3
    assert result["ignored_pixels"] == 1
    assert result["overall_accuracy_after_assignment"] == 1.0


def test_windowed_evaluation_rejects_multiband_rasters(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    from aurora_geointelligence.evaluation import evaluate_cluster_rasters

    profile = {
        "driver": "GTiff", "height": 2, "width": 2, "count": 2,
        "dtype": "uint8", "crs": "EPSG:4326",
        "transform": from_origin(0, 2, 1, 1),
    }
    predicted, reference = tmp_path / "pred-multi.tif", tmp_path / "ref-multi.tif"
    with rasterio.open(predicted, "w", **profile) as ds:
        ds.write(np.ones((2, 2, 2), dtype=np.uint8))
    with rasterio.open(reference, "w", **profile) as ds:
        ds.write(np.ones((2, 2, 2), dtype=np.uint8))
    with pytest.raises(ValueError, match="exatamente uma banda"):
        evaluate_cluster_rasters(str(predicted), str(reference))
