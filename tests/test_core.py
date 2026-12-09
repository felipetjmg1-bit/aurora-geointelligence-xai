from __future__ import annotations
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
import rasterio
from PIL import Image
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import aurora_geointelligence.core as core
from aurora_geointelligence.core import RasterData, cluster_image, load_raster, run_analysis, spectral_index


def make_image(path: Path) -> Path:
    arr = np.zeros((48, 64, 3), dtype=np.uint8)
    arr[:24, :32] = [20, 100, 180]
    arr[:24, 32:] = [40, 190, 70]
    arr[24:, :32] = [220, 150, 40]
    arr[24:, 32:] = [160, 50, 100]
    Image.fromarray(arr).save(path)
    return path


def test_load_png_and_basic_metadata(tmp_path):
    path = make_image(tmp_path / "sample.png")
    data = load_raster(path)
    assert data.bands.shape == (48, 64, 3)
    assert data.metadata["band_count"] == 3
    assert data.preview.size == (64, 48)


def test_reject_unsupported_file_extension(tmp_path):
    path = tmp_path / "sample.exe"
    path.write_bytes(b"not an image")
    with pytest.raises(ValueError, match="Formato não permitido"):
        load_raster(path)


def test_reject_corrupt_supported_image(tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"broken")
    with pytest.raises(ValueError):
        load_raster(path)


def test_upload_size_limit(tmp_path, monkeypatch):
    path = make_image(tmp_path / "sample.png")
    monkeypatch.setattr(core, "MAX_UPLOAD_BYTES", 1)
    with pytest.raises(ValueError, match="100 MB"):
        load_raster(path)


def test_upload_pixel_limit(tmp_path, monkeypatch):
    path = make_image(tmp_path / "sample.png")
    monkeypatch.setattr(core, "MAX_PIXELS", 100)
    with pytest.raises(ValueError, match="50 milhões de pixels"):
        load_raster(path)


def test_geotiff_metadata_and_resolution(tmp_path):
    path = tmp_path / "synthetic-georeferenced.tif"
    values = np.zeros((4, 10, 12), dtype=np.uint8)
    values[0] = 20
    values[1] = 60
    values[2] = 120
    values[3] = 200
    with rasterio.open(
        path, "w", driver="GTiff", height=10, width=12, count=4,
        dtype="uint8", crs="EPSG:3857", transform=from_origin(500000, 7000000, 0.5, 0.5),
    ) as dataset:
        dataset.write(values)
        dataset.update_tags(DATE_ACQUIRED="2026-01-02")
    data = load_raster(path)
    assert data.metadata["crs"] == "EPSG:3857"
    assert data.metadata["resolution"] == [0.5, 0.5]
    assert data.metadata["band_count"] == 4
    assert data.metadata["acquisition_date"] == "2026-01-02"


def test_clusters_are_deterministic_and_unlabeled(tmp_path):
    data = load_raster(make_image(tmp_path / "sample.png"))
    mask1, summary1 = cluster_image(data.preview, 4)
    mask2, summary2 = cluster_image(data.preview, 4)
    assert np.array_equal(np.asarray(mask1), np.asarray(mask2))
    assert summary1["effective_clusters"] == 4
    assert all("não representa" in row["interpretation"] for row in summary1["clusters"])
    assert summary1 == summary2


def test_cluster_count_validation(tmp_path):
    data = load_raster(make_image(tmp_path / "sample.png"))
    with pytest.raises(ValueError, match="2 e 8"):
        cluster_image(data.preview, 1)


def test_spectral_index_uses_explicit_one_based_bands():
    bands = np.zeros((4, 5, 4), dtype=np.float32)
    bands[:, :, 3] = 0.8  # band 4, NIR
    bands[:, :, 0] = 0.2  # band 1, red
    data = RasterData(bands, Image.new("RGB", (5, 4)), {"band_count": 4})
    _, summary = spectral_index(data, "NDVI", 4, 1)
    assert summary["index"] == "NDVI"
    assert summary["band_a_1_based"] == 4
    assert summary["mean"] == pytest.approx(0.6, abs=1e-4)
    assert "não é inferida" in summary["meaning_of_bands"]


def test_spectral_index_rejects_invalid_band():
    data = RasterData(np.zeros((2, 2, 3), dtype=np.float32), Image.new("RGB", (2, 2)), {})
    with pytest.raises(ValueError, match="entre 1 e 3"):
        spectral_index(data, "NDVI", 4, 1)


def test_run_analysis_treats_nenhum_as_no_index(tmp_path):
    input_path = make_image(tmp_path / "scene.png")
    _, _, index, _, _, report_json = run_analysis(str(input_path), 4, index_type="Nenhum", band_a=1, band_b=2)
    assert index is None
    assert json.loads(report_json)["spectral_index"] is None


def test_geotiff_band_element_limit(tmp_path, monkeypatch):
    path = tmp_path / "many-bands.tif"
    values = np.zeros((30, 10, 12), dtype=np.uint8)
    with rasterio.open(path, "w", driver="GTiff", height=10, width=12, count=30, dtype="uint8") as ds:
        ds.write(values)
    monkeypatch.setattr(core, "MAX_RASTER_ELEMENTS", 1000)
    with pytest.raises(ValueError, match="elementos"):
        load_raster(path)


def test_ui_sentinel_index_values_do_not_break_default_run(tmp_path):
    input_path = make_image(tmp_path / "scene.png")
    for sentinel in ("Nenhum", "none", "", "-"):
        _, _, index, _, archive, report_json = run_analysis(
            str(input_path), 4, sentinel, None, None
        )
        report = json.loads(report_json)
        assert index is None
        assert report["spectral_index"] is None
    Path(archive).unlink(missing_ok=True)


def test_end_to_end_creates_auditable_export(tmp_path):
    input_path = make_image(tmp_path / "scene.png")
    original, overlay, index, activation, archive, report_json = run_analysis(str(input_path), 4)
    report = json.loads(report_json)
    assert original.size == overlay.size
    assert index is None
    assert activation is None
    assert report["model_engine"] is None
    assert report["validation"]["scientific_accuracy_claimed"] is False
    with zipfile.ZipFile(archive) as z:
        assert {"analysis_report.json", "cluster_mask.png", "overlay.png"}.issubset(set(z.namelist()))
        bundled = json.loads(z.read("analysis_report.json"))
        assert bundled["analysis"]["effective_clusters"] == 4


class _StubEngine:
    class info:
        key = "stub"

    def embed(self, image):
        return np.ones(8, dtype=np.float32)

    def activation_map(self, image, size):
        return Image.new("RGB", size, (10, 20, 30))

    def describe(self):
        return {"engine": "stub-engine"}


def test_run_analysis_with_engine_exports_embedding_and_activation(tmp_path):
    input_path = make_image(tmp_path / "scene.png")
    _, _, _, activation, archive, report_json = run_analysis(str(input_path), 4, engine=_StubEngine())
    report = json.loads(report_json)
    assert report["model_engine"]["engine"] == "stub-engine"
    assert report["model_engine"]["embedding"]["dim"] == 8
    assert activation is not None
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
        assert {"activation_map.png", "embedding.json"}.issubset(names)
        assert json.loads(z.read("embedding.json"))["vector"] == [1.0] * 8


def test_torch_engine_embeds_and_maps():
    torch = pytest.importorskip("torch")
    from torchvision import models
    from aurora_geointelligence.engines import TorchEmbeddingEngine

    model = models.resnet18(weights=None)
    model.fc = torch.nn.Identity()
    engine = TorchEmbeddingEngine.from_model(model, torch)
    image = Image.fromarray((np.arange(64 * 80 * 3).reshape(64, 80, 3) % 255).astype(np.uint8))
    vector = engine.embed(image)
    assert vector.shape == (512,)
    assert np.isfinite(vector).all()
    activation = engine.activation_map(image, image.size)
    assert activation.size == image.size
    assert engine.describe()["license"] == "CC-BY-4.0"

def test_geotiff_nodata_is_masked_from_band_values(tmp_path):
    path = tmp_path / "nodata.tif"
    values = np.array([
        [[10, 10], [20, 20]],
        [[5, 5], [10, 10]],
        [[-9999, 30], [-9999, 60]],
    ], dtype=np.float32)
    with rasterio.open(
        path, "w", driver="GTiff", height=2, width=2, count=3,
        dtype="float32", nodata=-9999, crs="EPSG:4326",
        transform=from_origin(0, 2, 1, 1),
    ) as dataset:
        dataset.write(values)
    data = load_raster(path)
    assert np.isnan(data.bands[0, 0, 2])
    assert np.isnan(data.bands[1, 0, 2])
    assert np.isfinite(data.bands[0, 1, 2])


def test_spectral_index_rejects_all_invalid_pixels():
    bands = np.full((3, 3, 2), np.nan, dtype=np.float32)
    data = RasterData(bands, Image.new("RGB", (3, 3)), {})
    with pytest.raises(ValueError, match="Não há pixels válidos"):
        spectral_index(data, "NDVI", 1, 2)