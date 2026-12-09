from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from aurora_geointelligence.environmental_evidence import (
    classify_thresholds, inspect_raster, normalized_difference, run_change_detection,
    sentinel2_scl_valid_mask,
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

def test_sentinel2_scl_mask_excludes_cloud_shadow_and_invalid_classes():
    scl = np.array([[0, 1, 2, 3, 4, 5], [6, 7, 8, 9, 10, 11]], dtype=np.uint8)
    valid = sentinel2_scl_valid_mask(scl)
    assert valid.tolist() == [[False, False, True, False, True, True],
                              [True, True, False, False, False, False]]


def test_sentinel2_scl_mask_rejects_non_integer_or_non_2d_input():
    with pytest.raises(ValueError, match="2D de inteiros"):
        sentinel2_scl_valid_mask(np.array([1.0, 2.0]))
    with pytest.raises(ValueError, match="2D de inteiros"):
        sentinel2_scl_valid_mask(np.ones((2, 2), dtype=np.float32))


def test_change_detection_refuses_to_overwrite_input(tmp_path):
    before = write_scene(tmp_path / "before.tif", np.zeros((32, 32), dtype=np.float32))
    after = write_scene(tmp_path / "after.tif", np.ones((32, 32), dtype=np.float32))
    with pytest.raises(ValueError, match="não podem sobrescrever"):
        run_change_detection(before, after, before, tmp_path / "mask.tif")


def write_sentinel_stack(path: Path, red: float, nir: float, scl: np.ndarray):
    from rasterio.transform import from_origin
    with rasterio.open(
        path, "w", driver="GTiff", height=scl.shape[0], width=scl.shape[1],
        count=3, dtype="float32", crs="EPSG:32623",
        transform=from_origin(500000, 7800000, 10, 10), nodata=-9999,
    ) as ds:
        ds.write(np.full(scl.shape, red, dtype=np.float32), 1)
        ds.write(np.full(scl.shape, nir, dtype=np.float32), 2)
        ds.write(scl.astype(np.float32), 3)
    return path


def test_sentinel2_ndvi_change_pipeline_masks_scl_and_exports_evidence(tmp_path):
    from aurora_geointelligence.environmental_evidence import run_sentinel2_ndvi_change

    scl_before = np.full((4, 4), 4, dtype=np.uint8)
    scl_after = np.full((4, 4), 4, dtype=np.uint8)
    scl_after[0, 0] = 9  # cloud: excluded from the common valid footprint
    before = write_sentinel_stack(tmp_path / "s2_before.tif", 0.2, 0.6, scl_before)
    after = write_sentinel_stack(tmp_path / "s2_after.tif", 0.4, 0.6, scl_after)

    outputs = [tmp_path / name for name in ("ndvi_before.tif", "ndvi_after.tif",
                                             "ndvi_delta.tif", "decline_mask.tif")]
    report = run_sentinel2_ndvi_change(
        before, after, *outputs, red_band=1, nir_band=2, scl_band=3,
        ndvi_drop_threshold=0.2, block_size=32,
    )
    assert report["statistics"]["valid_pixels"] == 15
    assert report["statistics"]["ndvi_decline_pixels"] == 15
    assert report["statistics"]["ndvi_decline_area_hectares"] == pytest.approx(0.15)
    with rasterio.open(outputs[3]) as ds:
        mask = ds.read(1)
        assert mask[0, 0] == 255
        assert np.count_nonzero(mask == 1) == 15
    assert "not a deforestation classification" in report["interpretation"]


def test_sentinel2_ndvi_pipeline_rejects_output_collision(tmp_path):
    from aurora_geointelligence.environmental_evidence import run_sentinel2_ndvi_change

    scl = np.full((4, 4), 4, dtype=np.uint8)
    before = write_sentinel_stack(tmp_path / "s2_before.tif", 0.2, 0.6, scl)
    after = write_sentinel_stack(tmp_path / "s2_after.tif", 0.3, 0.6, scl)
    with pytest.raises(ValueError, match="quatro arquivos distintos"):
        run_sentinel2_ndvi_change(
            before, after, before, tmp_path / "b.tif", tmp_path / "c.tif", tmp_path / "d.tif"
        )


def test_scl_mask_rejects_out_of_range_codes():
    with pytest.raises(ValueError, match="fora do intervalo"):
        sentinel2_scl_valid_mask(np.array([[4, 12]], dtype=np.uint8))
