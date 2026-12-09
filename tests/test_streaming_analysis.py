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
    original, overlay, index_image, _, archive_path, report_json = core.run_analysis(
        str(source), n_clusters=3
    )
    report = json.loads(report_json)
    assert original.size == overlay.size
    assert index_image is None
    assert report["schema_version"] == "1.2.0"
    assert report["execution"]["aggregation"] == "vectorized_numpy_bincount_per_channel"
    assert "without redundant ZIP compression" in report["execution"]["archive_strategy"]
    assert report["preprocessing"]["mode"] == "windowed_geotiff"
    assert report["input"]["sha256"]
    assert report["execution"]["valid_pixels"] == 48 * 64 - 1
    assert report["execution"]["memory_strategy"].startswith("two-pass windowed")
    with zipfile.ZipFile(archive_path) as archive:
        names = set(archive.namelist())
        assert "analysis_report.json" in names
        assert "cluster_mask_georeferenced.tif" in names
        assert archive.getinfo("cluster_mask_georeferenced.tif").compress_type == zipfile.ZIP_STORED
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
    _, _, index_image, _, archive_path, report_json = core.run_analysis(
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
    assert report["execution"]["window_strategy"] == "fixed_size_fallback"
    assert report["preprocessing"]["window_height"] == 32
    assert report["preprocessing"]["window_width"] == 32
    assert report["execution"]["valid_pixels"] == 48 * 64 - 1
    assert report["preprocessing"]["sample_limit"] == 100
    assert report["preprocessing"]["sampling_strategy"] == "weighted_reservoir_by_window_valid_pixel_count"
    with zipfile.ZipFile(archive_path) as archive:
        assert "cluster_mask_georeferenced.tif" in archive.namelist()


def test_streaming_handles_four_bands_internal_mask_and_compressed_tiff(tmp_path):
    height, width = 48, 64
    rows, cols = np.indices((height, width))
    data = np.stack([
        (rows + cols + 10).astype(np.float32),
        (rows * 2 + cols + 20).astype(np.float32),
        (rows + cols * 3 + 30).astype(np.float32),
        (rows * 4 + cols * 2 + 40).astype(np.float32),
    ])
    source = tmp_path / "four-band-masked.tif"
    profile = {
        "driver": "GTiff", "height": height, "width": width,
        "count": 4, "dtype": "float32", "crs": "EPSG:4326",
        "transform": from_origin(12, -5, 0.01, 0.01),
        "compress": "deflate", "tiled": True,
        "blockxsize": 256, "blockysize": 256,
    }
    with rasterio.open(source, "w", **profile) as ds:
        ds.write(data)
        mask = np.full((height, width), 255, dtype=np.uint8)
        mask[:16, :16] = 0
        ds.write_mask(mask)

    _, _, index_image, archive_path, report_json = run_geotiff_analysis(
        str(source), n_clusters=3, block_size=32, sample_limit=100,
        index_type="NDVI", band_a=4, band_b=2,
    )
    report = json.loads(report_json)
    assert index_image is not None
    assert report["input"]["band_count"] == 4
    assert report["preprocessing"]["display_bands_1_based"] == [1, 2, 3]
    assert report["execution"]["total_pixels"] == height * width
    assert report["execution"]["valid_pixels"] == height * width - 16 * 16
    assert report["spectral_index"]["band_a_1_based"] == 4
    assert report["spectral_index"]["valid_pixel_fraction"] < 1.0
    with zipfile.ZipFile(archive_path) as archive:
        with archive.open("cluster_mask_georeferenced.tif") as stream:
            output_path = tmp_path / "four-band-mask-output.tif"
            output_path.write_bytes(stream.read())
        with rasterio.open(output_path) as output:
            result = output.read(1)
            assert np.all(result[:16, :16] == 255)
            assert output.crs.to_string() == "EPSG:4326"


def test_streaming_rejects_raster_with_no_valid_pixels(tmp_path):
    source = tmp_path / "all-invalid.tif"
    data = np.ones((3, 48, 64), dtype=np.float32)
    with rasterio.open(
        source, "w", driver="GTiff", height=48, width=64,
        count=3, dtype="float32", nodata=-9999,
        crs="EPSG:4326", transform=from_origin(12, -5, 0.01, 0.01),
    ) as ds:
        ds.write(data)
        ds.write_mask(np.zeros((48, 64), dtype=np.uint8))

    import pytest
    with pytest.raises(ValueError, match="não contém pixels válidos"):
        run_geotiff_analysis(str(source), n_clusters=3, block_size=32, sample_limit=100)


def test_generated_synthetic_fixture_runs_through_full_streaming_pipeline(tmp_path):
    import runpy

    generator_path = Path(__file__).resolve().parents[1] / "scripts" / "generate_synthetic_geotiff_fixture.py"
    generate = runpy.run_path(str(generator_path))["generate"]
    source = generate(tmp_path / "aurora_synthetic_4band_masked_256.tif")

    _, _, index_image, archive_path, report_json = run_geotiff_analysis(
        str(source), n_clusters=3, block_size=64, sample_limit=1000,
        index_type="NDVI", band_a=4, band_b=2,
    )
    report = json.loads(report_json)
    assert index_image is not None
    assert report["input"]["band_count"] == 4
    assert report["execution"]["total_pixels"] == 256 * 256
    assert report["execution"]["valid_pixels"] == 61807
    assert report["spectral_index"]["band_a_1_based"] == 4

    with zipfile.ZipFile(archive_path) as archive:
        assert "analysis_report.json" in archive.namelist()
        with archive.open("cluster_mask_georeferenced.tif") as stream:
            output_path = tmp_path / "fixture-cluster-mask.tif"
            output_path.write_bytes(stream.read())
    with rasterio.open(output_path) as output:
        result = output.read(1)
        assert output.crs.to_string() == "EPSG:4326"
        assert output.width == 256 and output.height == 256
        assert output.nodata == 255
        assert np.all(result[40:82, 30:92] == 255)


def test_streaming_mndwi_reports_green_swir_formula(tmp_path):
    source = make_multiband_geotiff(tmp_path / "scene-mndwi.tif")
    _, _, index_image, _, report_json = run_geotiff_analysis(
        str(source), n_clusters=3, index_type="MNDWI", band_a=2, band_b=1
    )
    report = json.loads(report_json)
    assert index_image is not None
    assert report["spectral_index"]["index"] == "MNDWI"
    assert report["spectral_index"]["formula"] == "(Green - SWIR) / (Green + SWIR)"
    assert report["spectral_index"]["index_definition"].startswith("NDVI uses NIR and Red")


def test_streaming_legacy_ndwi_alias_is_reported_as_mndwi(tmp_path):
    source = make_multiband_geotiff(tmp_path / "scene-ndwi-alias.tif")
    _, _, index_image, _, report_json = run_geotiff_analysis(
        str(source), n_clusters=3, index_type="NDWI", band_a=2, band_b=1
    )
    report = json.loads(report_json)
    assert index_image is not None
    assert report["spectral_index"]["index"] == "MNDWI"
    assert report["spectral_index"]["formula"] == "(Green - SWIR) / (Green + SWIR)"
