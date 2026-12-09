import json

import rasterio

from scripts.generate_synthetic_pilot_evidence import generate


def test_synthetic_evidence_is_explicitly_non_scientific_and_reproducible(tmp_path):
    report = generate(tmp_path)

    assert report["evidence_type"] == "synthetic_engineering_fixture"
    assert report["scientific_validity"] is False
    assert report["generator_seed"] == 20261209
    assert report["intake_grid_check"]["all_inputs_exactly_aligned"] is True
    assert report["synthetic_class_transitions_pixel_counts"]["3->30"] > 0

    for name in (
        "synthetic_sentinel2_4band.tif",
        "synthetic_mapbiomas_before.tif",
        "synthetic_mapbiomas_after.tif",
    ):
        with rasterio.open(tmp_path / name) as dataset:
            assert dataset.crs.to_string() == "EPSG:32723"
            assert dataset.width == 256
            assert dataset.height == 256
            assert dataset.tags()["evidence_type"] == "synthetic_engineering_fixture"

    manifest = json.loads(
        (tmp_path / "synthetic_intake_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["scientific_validity"] is False
    assert len(report["files"]["synthetic_sentinel2_4band.tif"]["sha256"]) == 64
