import json

import numpy as np
import pytest
import rasterio
from affine import Affine
from rasterio.transform import from_origin

from scripts.prepare_mg_pilot import build_manifest, inspect_raster


def write_raster(path, *, crs="EPSG:32723", transform=None, value=1):
    data = np.full((64, 64), value, dtype=np.uint16)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=64,
        width=64,
        count=1,
        dtype="uint16",
        crs=crs,
        transform=transform if transform is not None else from_origin(600000, 7800000, 10, 10),
        nodata=0,
    ) as dst:
        dst.write(data, 1)
        dst.set_band_description(1, "test-band")
        dst.update_tags(source="unit-test")
    return path


def test_build_manifest_records_hashes_metadata_and_exact_grid(tmp_path):
    sentinel = write_raster(tmp_path / "sentinel.tif")
    before = write_raster(tmp_path / "before.tif", value=2)
    after = write_raster(tmp_path / "after.tif", value=3)
    output = tmp_path / "manifest.json"
    manifest = build_manifest(str(sentinel), str(before), str(after), str(output))
    assert manifest["status"] == "ready_for_analyst_review"
    assert manifest["grid_check"]["all_inputs_exactly_aligned"] is True
    assert len(manifest["rasters"]) == 3
    assert all(len(item["sha256"]) == 64 for item in manifest["rasters"])
    assert all(item["driver"] == "GTiff" for item in manifest["rasters"])
    assert manifest["rasters"][0]["band_descriptions"] == ["test-band"]
    assert json.loads(output.read_text(encoding="utf-8"))["study_id"] == "aurora-mg-001"


def test_build_manifest_flags_grid_mismatch(tmp_path):
    sentinel = write_raster(tmp_path / "sentinel.tif")
    before = write_raster(tmp_path / "before.tif")
    after = write_raster(tmp_path / "after.tif", transform=from_origin(600010, 7800000, 10, 10))
    manifest = build_manifest(
        str(sentinel), str(before), str(after), str(tmp_path / "manifest.json")
    )
    assert manifest["status"] == "alignment_required"
    assert manifest["grid_check"]["all_inputs_exactly_aligned"] is False


def test_build_manifest_rejects_missing_crs(tmp_path):
    sentinel = write_raster(tmp_path / "sentinel.tif", crs=None)
    before = write_raster(tmp_path / "before.tif")
    after = write_raster(tmp_path / "after.tif")
    with pytest.raises(ValueError, match="CRS ausente"):
        build_manifest(str(sentinel), str(before), str(after), str(tmp_path / "manifest.json"))


def test_build_manifest_rejects_identity_transform(tmp_path):
    sentinel = write_raster(tmp_path / "sentinel.tif", transform=Affine.identity())
    before = write_raster(tmp_path / "before.tif")
    after = write_raster(tmp_path / "after.tif")
    with pytest.raises(ValueError, match="geotransformação ausente"):
        build_manifest(str(sentinel), str(before), str(after), str(tmp_path / "manifest.json"))


def test_build_manifest_rejects_output_aliasing_input_without_modifying_source(tmp_path):
    sentinel = write_raster(tmp_path / "sentinel.tif")
    before = write_raster(tmp_path / "before.tif")
    after = write_raster(tmp_path / "after.tif")
    original_bytes = sentinel.read_bytes()
    with pytest.raises(ValueError, match="coincide com um raster de entrada"):
        build_manifest(str(sentinel), str(before), str(after), str(sentinel))
    assert sentinel.read_bytes() == original_bytes
    with rasterio.open(sentinel) as dataset:
        assert dataset.count == 1
        assert dataset.crs is not None


def test_inspect_raster_rejects_vrt_even_when_named_tif(tmp_path):
    disguised_vrt = tmp_path / "disguised.tif"
    disguised_vrt.write_text(
        '<VRTDataset rasterXSize="64" rasterYSize="64"></VRTDataset>', encoding="utf-8"
    )
    with pytest.raises(rasterio.errors.RasterioError):
        inspect_raster("untrusted_input", str(disguised_vrt))


def test_build_manifest_rejects_missing_file(tmp_path):
    before = write_raster(tmp_path / "before.tif")
    after = write_raster(tmp_path / "after.tif")
    with pytest.raises(FileNotFoundError, match="arquivo não encontrado"):
        build_manifest(
            str(tmp_path / "missing.tif"), str(before), str(after), str(tmp_path / "manifest.json")
        )
