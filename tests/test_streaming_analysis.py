from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import aurora_geointelligence.core as core
from aurora_geointelligence.streaming_analysis import run_geotiff_analysis


def make_multiband_geotiff(path: Path, height: int = 48, width: int = 64) -> Path:
    rows, cols = np.indices((height, width))
    data = np.stack([
        (rows * 3 + cols).astype(np.float32),
        (rows + cols * 2 + 10).astype(np.float32),
        (rows * 2 + cols + 20).astype(np.float32),
    ])
    data[:, 0, 0] = -9999
    with rasterio.open(
        path, "w", driver="GTiff", height=height, width=width,
        count=3, dtype="float32", nodata=-9999, crs="EPSG:4326",
        transform=from_origin(12, -5, 0.01, 0.01),
    ) as ds:
        ds.write(data)
    return path


def test_geotiff_analysis_uses_windowed_pipeline_and_exports_georeferenced_outputs(tmp_path, monkeypatch):
    source = make_multiband_geotiff(tmp_path / "scene.tif")
    # The streaming path must not be blocked by the legacy whole-array pixel cap.
    monkeypatch.setattr(core, "MAX_PIXELS", 10)
    original, overlay, index_image, archive_path, report_json = core.run_analysis(
        str(source), n_clusters=3
    )
    report = json.loads(report_json)
    assert original.size == overlay.size
    assert index_image is None
    assert report["schema_version"] == "1.1.0"
    assert report["preprocessing"]["mode"] == "windowed_geotiff"
    assert report["input"]["sha256"]
    assert report["execution"]["valid_pixels"] == 48 * 64 - 1
    assert report["execution"]["memory_strategy"].startswith("two-pass windowed")
    with zipfile.ZipFile(archive_path) as archive:
        names = set(archive.namelist())
        assert "analysis_report.json" in names
        assert "cluster_mask_georeferenced.tif" in names
        with archive.open("cluster_mask_georeferenced.tif") as stream:
            import tempfile
            output_path = tmp_path / "cluster_mask.tif"
            output_path.write_bytes(stream.read())
        with rasterio.open(output_path) as output:
            assert output.crs.to_string() == "EPSG:4326"
            assert output.transform == from_origin(12, -5, 0.01, 0.01)
            assert output.width == 64 and output.height == 48
            assert output.nodata == 255


def test_geotiff_streaming_spectral_index_is_written_by_window(tmp_path):
    source = make_multiband_geotiff(tmp_path / "scene-index.tif")
    _, _, index_image, archive_path, report_json = core.run_analysis(
        str(source), 3, "NDVI", 3, 1
    )
    report = json.loads(report_json)
    assert index_image is not None
    assert report["spectral_index"]["index"] == "NDVI"
    assert report["spectral_index"]["band_a_1_based"] == 3
    with zipfile.ZipFile(archive_path) as archive:
        assert "spectral_index_georeferenced.tif" in archive.namelist()



def test_streaming_pipeline_covers_multiple_windows(tmp_path):
    source = make_multiband_geotiff(tmp_path / "multi-window.tif")
    _, _, _, archive_path, report_json = run_geotiff_analysis(
        str(source), n_clusters=3, block_size=32, sample_limit=100
    )
    report = json.loads(report_json)
    assert report["execution"]["window_count"] == 4
    assert report["execution"]["valid_pixels"] == 48 * 64 - 1
    assert report["preprocessing"]["sample_limit"] == 100
    assert report["preprocessing"]["sampling_strategy"] == "weighted_reservoir_by_window_valid_pixel_count"
    with zipfile.ZipFile(archive_path) as archive:
        assert "cluster_mask_georeferenced.tif" in archive.namelist()
