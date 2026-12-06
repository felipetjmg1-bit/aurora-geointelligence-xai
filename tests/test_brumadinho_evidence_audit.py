from pathlib import Path
import importlib.util
import numpy as np
import rasterio
from rasterio.transform import from_origin

MODULE_PATH = Path(__file__).parents[1] / "scripts" / "audit_brumadinho_evidence.py"
SPEC = importlib.util.spec_from_file_location("audit_brumadinho_evidence", MODULE_PATH)
AUDIT = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(AUDIT)


def _write(path: Path, data: np.ndarray, transform=None):
    with rasterio.open(path, "w", driver="GTiff", width=data.shape[1], height=data.shape[0],
                       count=1, dtype=data.dtype, crs="EPSG:32723",
                       transform=transform or from_origin(500000, 7800000, 10, 10), nodata=0) as dst:
        dst.write(data, 1)


def test_inspect_raster_reports_hash_grid_and_valid_fraction(tmp_path):
    path = tmp_path / "sample.tif"
    _write(path, np.array([[1, 2], [0, 4]], dtype=np.uint8))
    report = AUDIT.inspect_raster(path)
    assert len(report["sha256"]) == 64
    assert report["crs"] == "EPSG:32723"
    assert report["valid_pixels"] == 3
    assert report["nodata_pixels"] == 1
    assert report["valid_fraction"] == 0.75


def test_same_grid_rejects_shifted_transform(tmp_path):
    a, b = tmp_path / "a.tif", tmp_path / "b.tif"
    _write(a, np.ones((2, 2), dtype=np.uint8))
    _write(b, np.ones((2, 2), dtype=np.uint8), from_origin(500010, 7800000, 10, 10))
    assert AUDIT.same_grid(AUDIT.inspect_raster(a), AUDIT.inspect_raster(a))
    assert not AUDIT.same_grid(AUDIT.inspect_raster(a), AUDIT.inspect_raster(b))


def test_seasonal_day_gap_uses_day_of_year():
    assert AUDIT.seasonal_day_gap("2024-07-19", "2025-06-29") == 21
    assert AUDIT.seasonal_day_gap("2024-08-23", "2025-08-10") == 14
