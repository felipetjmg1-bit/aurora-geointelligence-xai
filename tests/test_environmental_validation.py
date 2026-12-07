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


def test_spatial_holdout_uses_only_heldout_blocks_and_reports_block_bootstrap(tmp_path):
    from aurora_geointelligence.environmental_validation import evaluate_change_spatial_holdout

    size, block = 256, 32
    predicted_values = np.zeros((size, size), dtype=np.uint8)
    reference_before_values = np.full((size, size), 3, dtype=np.uint8)
    reference_after_values = np.full((size, size), 3, dtype=np.uint8)
    for row in range(0, size, block):
        for col in range(0, size, block):
            change = np.zeros((block, block), dtype=np.uint8)
            change[: block // 2, :] = 1
            predicted_values[row:row + block, col:col + block] = change
            reference_after_values[row:row + block, col:col + block] = np.where(
                change == 1, 1, 3
            )

    predicted = write_classes(tmp_path / "predicted.tif", predicted_values)
    before = write_classes(tmp_path / "before.tif", reference_before_values)
    after = write_classes(tmp_path / "after.tif", reference_after_values)

    first = evaluate_change_spatial_holdout(
        predicted, before, after, forest_class_codes=(3,),
        block_size=block, test_fraction=0.25, random_state=17,
        buffer_blocks=1, bootstrap_repeats=100,
    )
    second = evaluate_change_spatial_holdout(
        predicted, before, after, forest_class_codes=(3,),
        block_size=block, test_fraction=0.25, random_state=17,
        buffer_blocks=1, bootstrap_repeats=100,
    )

    assert first["method"] == "spatial_block_holdout_with_block_bootstrap"
    assert first["spatial_split"]["test_block_coordinates_row_col"] == second["spatial_split"]["test_block_coordinates_row_col"]
    assert first["spatial_split"]["test_blocks"] == 16
    assert first["spatial_split"]["buffer_excluded_blocks"] > 0
    assert first["spatial_split"]["calibration_blocks_available"] >= 2
    assert first["metrics"]["precision"] == pytest.approx(1.0)
    assert first["metrics"]["recall"] == pytest.approx(1.0)
    assert first["metrics"]["f1"] == pytest.approx(1.0)
    assert first["metrics"]["iou"] == pytest.approx(1.0)
    assert first["confidence_intervals_95_block_bootstrap"]["f1"]["lower_95"] == pytest.approx(1.0)
    assert first["confidence_intervals_95_block_bootstrap"]["f1"]["upper_95"] == pytest.approx(1.0)
    assert first["spatial_split"]["prediction_and_threshold_must_be_frozen_before_test"] is True


def test_spatial_holdout_rejects_too_few_blocks(tmp_path):
    from aurora_geointelligence.environmental_validation import evaluate_change_spatial_holdout

    values = np.ones((64, 64), dtype=np.uint8)
    predicted = write_classes(tmp_path / "predicted.tif", values)
    before = write_classes(tmp_path / "before.tif", values * 3)
    after = write_classes(tmp_path / "after.tif", values)
    with pytest.raises(ValueError, match="ao menos 8 blocos"):
        evaluate_change_spatial_holdout(
            predicted, before, after, forest_class_codes=(3,), block_size=32,
            buffer_blocks=0, bootstrap_repeats=100,
        )


def test_stac_search_uses_mocked_network_and_returns_query_provenance(monkeypatch):
    import json
    from unittest.mock import MagicMock

    import aurora_geointelligence.data_catalog as catalog

    monkeypatch.setattr(
        catalog, "validate_public_https_url", lambda url: url
    )
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        {"features": [{"id": "S2-1", "properties": {}, "assets": {}}]}
    ).encode()
    opener = MagicMock()
    opener.open.return_value = response
    monkeypatch.setattr(catalog, "build_opener", lambda *_: opener)

    report = catalog.search_sentinel2_l2a(
        (-60, -20, -59, -19), "2025-01-01", "2025-01-02"
    )
    assert report["matched_scenes"] == 1
    assert len(report["query_sha256"]) == 64
    assert report["catalog_endpoint"] == catalog.EARTH_SEARCH_STAC
    opener.open.assert_called_once()


def test_stac_rejects_oversized_response_without_network(monkeypatch):
    from unittest.mock import MagicMock

    import aurora_geointelligence.data_catalog as catalog

    monkeypatch.setattr(
        catalog, "validate_public_https_url", lambda url: url
    )
    response = MagicMock()
    response.__enter__.return_value.read.return_value = (
        b"x" * (catalog.MAX_RESPONSE_BYTES + 1)
    )
    opener = MagicMock()
    opener.open.return_value = response
    monkeypatch.setattr(catalog, "build_opener", lambda *_: opener)

    with pytest.raises(ValueError, match="10 MiB"):
        catalog.search_sentinel2_l2a(
            (-60, -20, -59, -19), "2025-01-01", "2025-01-02"
        )


def test_stac_bounds_timeout_before_network():
    with pytest.raises(ValueError, match="timeout_seconds"):
        search_sentinel2_l2a(
            (-60, -20, -59, -19), "2025-01-01", "2025-01-02",
            timeout_seconds=999,
        )
