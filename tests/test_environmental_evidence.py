from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from aurora_geointelligence.environmental_evidence import (
    classify_thresholds, inspect_raster, normalized_difference, run_change_detection,
)


def write_scene(path: Path, values: np.ndarray, *, crs="EPSG:32623", transform=None):
    transform = transform or from_origin(500000, 7800000, 10, 10)
    with rasterio.open(
        path, "w", driver="GTiff", height=values.shape[0], width=values.shape[1],
        count=1, dtype="float32", crs=crs, transform=transform, nodata=-9999,
    ) as ds:
        ds.write(values.astype(np.float32), 1)
    return path


def test_normalized_difference_preserves_invalid_pixels():
    a = np.array([[3, 0], [np.nan, 5]], dtype=np.float32)
    b = np.array([[1, 0], [2, -5]], dtype=np.float32)
    result = normalized_difference(a, b)
    assert result[0, 0] == pytest.approx(0.5)
    assert np.isnan(result[0, 1])
    assert np.isnan(result[1, 0])
    assert np.isnan(result[1, 1])


def test_threshold_classifier_marks_uncertainty_and_nodata():
    values = np.array([[-0.5, 0.0, 0.5, 1.0, np.nan]], dtype=np.float32)
    classes, uncertain = classify_thresholds(values, lower=0.0, upper=0.8, uncertainty_margin=0.1)
    assert classes.tolist() == [[0, 1, 1, 2, 255]]
    assert uncertain.tolist() == [[False, True, False, False, False]]


def test_inspect_raster_reports_valid_fraction_hash_and_area(tmp_path):
    source = write_scene(tmp_path / "quality.tif", np.array([[1, 2], [3, -9999]], dtype=np.float32))
    report = inspect_raster(source, block_size=32)
    assert report["quality"]["joint_valid_pixels"] == 3
    assert report["quality"]["joint_valid_fraction"] == pytest.approx(0.75)
    assert report["quality"]["pixel_area_hectares"] == pytest.approx(0.01)
    assert len(report["source"]["sha256"]) == 64


def test_temporal_change_writes_windowed_geotiffs_and_reports_area(tmp_path):
    before = write_scene(tmp_path / "before.tif", np.zeros((64, 64), dtype=np.float32))
    after_values = np.zeros((64, 64), dtype=np.float32)
    after_values[:32, :32] = 0.5
    after = write_scene(tmp_path / "after.tif", after_values)
    delta_path, mask_path = tmp_path / "delta.tif", tmp_path / "change.tif"
    report = run_change_detection(
        before, after, delta_path, mask_path, band=1, threshold=0.2, block_size=32
    )
    assert report["statistics"]["changed_pixels"] == 1024
    assert report["statistics"]["changed_area_hectares"] == pytest.approx(10.24)
    with rasterio.open(mask_path) as ds:
        mask = ds.read(1)
        assert np.count_nonzero(mask == 1) == 1024
        assert ds.crs.to_string() == "EPSG:32623"
    with rasterio.open(delta_path) as ds:
        assert ds.read(1)[0, 0] == pytest.approx(0.5)


def test_temporal_change_rejects_misaligned_scenes(tmp_path):
    before = write_scene(tmp_path / "before.tif", np.zeros((64, 64), dtype=np.float32))
    after = write_scene(tmp_path / "after.tif", np.zeros((64, 64), dtype=np.float32),
                        transform=from_origin(500010, 7800000, 10, 10))
    with pytest.raises(ValueError, match="não estão alinhadas"):
        run_change_detection(before, after, tmp_path / "d.tif", tmp_path / "m.tif")
