from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurora_geointelligence.core import RasterData, spectral_index


def _raster(green: float, swir: float) -> RasterData:
    bands = np.zeros((2, 2, 2), dtype=np.float32)
    bands[:, :, 0] = green
    bands[:, :, 1] = swir
    return RasterData(bands, Image.new("RGB", (2, 2)), {"band_count": 2})


def test_mndwi_uses_green_minus_swir_formula():
    _, report = spectral_index(_raster(0.8, 0.2), "MNDWI", 1, 2)
    assert report["index"] == "MNDWI"
    assert report["formula"] == "(Green - SWIR) / (Green + SWIR)"
    assert report["mean"] == pytest.approx(0.6)


def test_legacy_ndwi_alias_is_reported_as_mndwi():
    _, report = spectral_index(_raster(0.8, 0.2), "NDWI", 1, 2)
    assert report["index"] == "MNDWI"
    assert report["mean"] == pytest.approx(0.6)


def test_mndwi_rejects_same_band():
    with pytest.raises(ValueError, match="duas bandas diferentes"):
        spectral_index(_raster(0.8, 0.2), "MNDWI", 1, 1)
