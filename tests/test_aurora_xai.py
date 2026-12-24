import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from aurora_xai.indices import normalized_difference
from aurora_xai.clustering import cluster_spectra
from aurora_xai.cli import analyze


def _write_scene(path):
    data = np.random.default_rng(9).uniform(.05, .9, (5, 32, 32)).astype("float32")
    with rasterio.open(path, "w", driver="GTiff", height=32, width=32, count=5,
                       dtype="float32", crs="EPSG:32623",
                       transform=from_origin(0, 1000, 10, 10)) as dataset:
        dataset.write(data)
    return path


def _band_map():
    return {"red": 1, "green": 2, "nir": 3, "swir1": 4, "swir2": 5}


def test_indices():
    out = normalized_difference(np.array([2., 1., 0.]), np.array([1., 1., 0.]))
    assert np.isclose(out[0], 1 / 3)
    assert out[1] == 0
    assert np.isnan(out[2])


def test_cluster_repeatable():
    values = np.vstack([np.zeros((30, 5)), np.ones((30, 5))]).astype("float32")
    first, first_info = cluster_spectra(values, 2, 42)
    second, second_info = cluster_spectra(values, 2, 42)
    assert np.array_equal(first, second)
    assert first_info == second_info


def test_report_hash_metrics_repeat(tmp_path):
    path = _write_scene(tmp_path / "scene.tif")
    first = analyze(path, tmp_path / "a.json", _band_map(), 3)
    second = analyze(path, tmp_path / "b.json", _band_map(), 3)
    assert first["provenance"]["input_sha256"] == second["provenance"]["input_sha256"]
    assert first["provenance"]["report_content_sha256"] == second["provenance"]["report_content_sha256"]
    assert first["processing"]["indices"] == second["processing"]["indices"]
    assert json.loads((tmp_path / "a.json").read_text())["schema_version"] == "1.0.0"


def test_analyze_rejects_output_equal_to_input_without_modifying_source(tmp_path):
    source = _write_scene(tmp_path / "scene.tif")
    original = source.read_bytes()
    with pytest.raises(ValueError, match="aliases the input raster"):
        analyze(source, source, _band_map(), 3)
    assert source.read_bytes() == original
    with rasterio.open(source) as dataset:
        assert dataset.count == 5


def test_analyze_rejects_hard_link_alias_without_modifying_source(tmp_path):
    source = _write_scene(tmp_path / "scene.tif")
    output_alias = tmp_path / "report.json"
    try:
        output_alias.hardlink_to(source)
    except (AttributeError, OSError):
        pytest.skip("Hard links are not supported in this environment.")
    original = source.read_bytes()
    with pytest.raises(ValueError, match="aliases the input raster"):
        analyze(source, output_alias, _band_map(), 3)
    assert source.read_bytes() == original
    assert output_alias.read_bytes() == original


def test_analyze_rejects_symlink_alias_without_modifying_source(tmp_path):
    source = _write_scene(tmp_path / "scene.tif")
    output_alias = tmp_path / "report.json"
    try:
        output_alias.symlink_to(source)
    except (NotImplementedError, OSError):
        pytest.skip("Symbolic links are not supported in this environment.")
    original = source.read_bytes()
    with pytest.raises(ValueError, match="aliases the input raster"):
        analyze(source, output_alias, _band_map(), 3)
    assert source.read_bytes() == original
