import numpy as np
import rasterio
from rasterio.transform import from_origin

from aurora_xai.reference_validation import validate_clusters_against_reference


def test_spatial_reference_validation_is_repeatable(tmp_path):
    scene_path = tmp_path / "scene.tif"
    reference_path = tmp_path / "mapbiomas_reference.tif"
    width = 40
    height = 40
    data = np.zeros((5, height, width), dtype=np.float32)
    reference = np.zeros((height, width), dtype=np.uint8)
    for col in range(width):
        class_code = 1 if col % 2 == 0 else 2
        reference[:, col] = class_code
        values = (0.1, 0.2, 0.8, 0.15, 0.1) if class_code == 1 else (
            0.5, 0.6, 0.15, 0.65, 0.7
        )
        data[:, :, col] = np.asarray(values, dtype=np.float32)[:, None]

    transform = from_origin(500000, 7800000, 10, 10)
    with rasterio.open(
        scene_path, "w", driver="GTiff", height=height, width=width,
        count=5, dtype="float32", crs="EPSG:31983", transform=transform,
    ) as dataset:
        dataset.write(data)
    with rasterio.open(
        reference_path, "w", driver="GTiff", height=height, width=width,
        count=1, dtype="uint8", crs="EPSG:31983", transform=transform, nodata=0,
    ) as dataset:
        dataset.write(reference, 1)

    mapping = {"red": 1, "green": 2, "nir": 3, "swir1": 4, "swir2": 5}
    first = validate_clusters_against_reference(
        scene_path, reference_path, mapping, clusters=2, random_state=17
    )
    second = validate_clusters_against_reference(
        scene_path, reference_path, mapping, clusters=2, random_state=17
    )
    assert first == second
    assert first["validation_type"] == "SPATIAL_HOLDOUT_CARTOGRAPHIC_AGREEMENT_NOT_FIELD_TRUTH"
    assert first["split"]["calibration_pixels"] == 800
    assert first["split"]["evaluation_pixels"] == 800
    assert len(first["reference_product"]["metadata"]["source_window_sha256"]) == 64
    assert first["metrics"]["overall_accuracy"] == 1.0
    assert first["metrics"]["macro_f1"] == 1.0
