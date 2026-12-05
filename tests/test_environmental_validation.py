import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from aurora_geointelligence.environmental_validation import evaluate_change_against_reference
from aurora_geointelligence.data_catalog import mapbiomas_catalog_info, search_sentinel2_l2a


def write_classes(path, values):
    with rasterio.open(path, "w", driver="GTiff", height=values.shape[0], width=values.shape[1],
                       count=1, dtype="uint8", crs="EPSG:32623",
                       transform=from_origin(500000, 7800000, 30, 30), nodata=255) as ds:
        ds.write(values.astype("uint8"), 1)
    return path


def test_reference_evaluation_confusion_matrix_and_metrics(tmp_path):
    predicted = write_classes(tmp_path / "pred.tif", np.array([[1, 1], [0, 0]], dtype=np.uint8))
    before = write_classes(tmp_path / "before.tif", np.array([[3, 3], [3, 1]], dtype=np.uint8))
    after = write_classes(tmp_path / "after.tif", np.array([[1, 3], [1, 1]], dtype=np.uint8))
    report = evaluate_change_against_reference(
        predicted, before, after, forest_class_codes=(3,), block_size=32
    )
    assert report["confusion_matrix"] == {
        "true_positive": 1, "false_positive": 1, "false_negative": 1, "true_negative": 1
    }
    assert report["metrics"]["precision"] == pytest.approx(0.5)
    assert report["metrics"]["recall"] == pytest.approx(0.5)
    assert report["metrics"]["f1"] == pytest.approx(0.5)
    assert report["metrics"]["iou"] == pytest.approx(1 / 3)


def test_reference_evaluation_rejects_grid_mismatch(tmp_path):
    predicted = write_classes(tmp_path / "pred.tif", np.ones((2, 2), dtype=np.uint8))
    before = write_classes(tmp_path / "before.tif", np.ones((2, 2), dtype=np.uint8))
    after = tmp_path / "after.tif"
    with rasterio.open(after, "w", driver="GTiff", height=2, width=2, count=1,
                       dtype="uint8", crs="EPSG:4326", transform=from_origin(0, 2, 1, 1)) as ds:
        ds.write(np.ones((2, 2), dtype=np.uint8), 1)
    with pytest.raises(ValueError, match="dimensões, CRS e transform"):
        evaluate_change_against_reference(predicted, before, after, forest_class_codes=(3,))


def test_mapbiomas_catalog_metadata_has_official_collection():
    info = mapbiomas_catalog_info()
    assert info["collection"] == "MapBiomas Brazil Collection 11"
    assert "mapbiomas-public" in info["earth_engine_asset"]


@pytest.mark.parametrize("bbox", [(1, 2, 0, 3), (181, -1, 182, 1), (0, -91, 1, 0)])
def test_stac_rejects_invalid_bbox_before_network(bbox):
    with pytest.raises(ValueError, match="BBox inválida"):
        search_sentinel2_l2a(bbox, "2025-01-01", "2025-01-02")


def test_stac_rejects_invalid_dates_before_network():
    with pytest.raises(ValueError, match="(?i)data final"):
        search_sentinel2_l2a((-60, -10, -59, -9), "2025-02-02", "2025-02-01")
