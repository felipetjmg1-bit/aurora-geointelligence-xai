from __future__ import annotations

import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from aurora_geointelligence.raster_windows import iter_raster_windows, sha256_file


def make_geotiff(path: Path, height: int = 1100, width: int = 1000) -> Path:
    values = np.arange(height * width, dtype=np.float32).reshape(height, width)
    values[0, 0] = -9999
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=2,
        dtype="float32",
        nodata=-9999,
        crs="EPSG:4326",
        transform=from_origin(10, 20, 0.01, 0.01),
    ) as dataset:
        dataset.write(values, 1)
        dataset.write(values * 2, 2)
    return path


def test_iterates_large_raster_in_bounded_windows(tmp_path):
    path = make_geotiff(tmp_path / "large.tif")
    windows = list(iter_raster_windows(path, block_size=512))
    assert len(windows) == 6
    assert sum(item.data.shape[0] * item.data.shape[1] for item in windows) == 1100 * 1000
    assert all(item.data.shape[2] == 2 for item in windows)
    assert max(item.data.shape[0] for item in windows) <= 512
    assert max(item.data.shape[1] for item in windows) <= 512


def test_window_reader_preserves_nodata_as_nan_and_band_selection(tmp_path):
    path = make_geotiff(tmp_path / "nodata.tif", height=32, width=32)
    first = next(iter_raster_windows(path, block_size=32, indexes=(1,)))
    assert first.data.shape == (32, 32, 1)
    assert np.isnan(first.data[0, 0, 0])
    assert np.isfinite(first.data[0, 1, 0])


def test_window_reader_rejects_invalid_configuration(tmp_path):
    path = make_geotiff(tmp_path / "small.tif", height=8, width=8)
    with pytest.raises(ValueError, match="block_size"):
        list(iter_raster_windows(path, block_size=0))
    with pytest.raises(ValueError, match="bandas"):
        list(iter_raster_windows(path, indexes=(3,)))


def test_sha256_streaming_matches_standard_library(tmp_path):
    path = tmp_path / "payload.bin"
    payload = bytes(range(256)) * 1000
    path.write_bytes(payload)
    assert sha256_file(path, chunk_size=997) == hashlib.sha256(payload).hexdigest()


def test_sha256_rejects_invalid_chunk_size(tmp_path):
    path = tmp_path / "payload.bin"
    path.write_bytes(b"data")
    with pytest.raises(ValueError, match="chunk_size"):
        sha256_file(path, chunk_size=0)


def _write_tiled_for_layout(path: Path, height: int = 600, width: int = 530) -> Path:
    profile = {
        "driver": "GTiff", "height": height, "width": width,
        "count": 2, "dtype": "uint16", "crs": "EPSG:4326",
        "transform": from_origin(10, 20, 0.1, 0.1),
        "tiled": True, "blockxsize": 256, "blockysize": 256,
    }
    with rasterio.open(path, "w", **profile) as ds:
        values = np.arange(height * width, dtype=np.uint16).reshape(height, width)
        ds.write(values, 1)
        ds.write(values + 1, 2)
    return path


def test_tiled_geotiff_uses_native_block_layout_when_within_limit(tmp_path):
    from aurora_geointelligence.raster_windows import resolve_window_layout

    source = _write_tiled_for_layout(tmp_path / "tiled.tif")
    assert resolve_window_layout(source, 512, (1, 2)) == (
        256, 256, "native_geotiff_blocks"
    )
    windows = list(iter_raster_windows(source, block_size=512, indexes=(1, 2)))
    assert len(windows) == 3 * 3
    assert windows[0].data.shape == (256, 256, 2)
    assert windows[-1].data.shape == (88, 18, 2)
    assert windows[0].transform == from_origin(10, 20, 0.1, 0.1)


def test_native_blocks_respect_requested_window_limit(tmp_path):
    from aurora_geointelligence.raster_windows import resolve_window_layout

    source = _write_tiled_for_layout(tmp_path / "tiled-small-limit.tif")
    assert resolve_window_layout(source, 128, (1,)) == (
        128, 128, "fixed_size_fallback"
    )
    windows = list(iter_raster_windows(source, block_size=128, indexes=(1,)))
    assert len(windows) == 5 * 5
    assert all(item.data.shape[0] <= 128 and item.data.shape[1] <= 128 for item in windows)
