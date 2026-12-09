from __future__ import annotations

import json
import zipfile
from pathlib import Path

from PIL import Image

from aurora_geointelligence import services


def test_default_gradio_none_label_is_normalized_to_no_index():
    assert services._normalize_index_type("Nenhum") is None
    assert services._normalize_index_type(None) is None
    assert services._normalize_index_type("NDVI") == "NDVI"
    assert services._normalize_index_type("mndwi") == "MNDWI"


def test_invalid_index_and_non_integer_values_are_rejected():
    import pytest

    with pytest.raises(ValueError, match="Índice espectral inválido"):
        services._normalize_index_type("NDWI")
    with pytest.raises(ValueError, match="inteiro finito"):
        services._optional_integer(float("nan"), name="Banda A")
    with pytest.raises(ValueError, match="inteiro finito"):
        services._optional_integer(2.5, name="Banda A")


def test_default_user_flow_skips_spectral_index(tmp_path, monkeypatch):
    source = tmp_path / "user-upload.png"
    source.write_bytes(b"synthetic-placeholder")
    monkeypatch.setattr(services, "validate_upload", lambda _path: source)
    monkeypatch.setattr(services, "cleanup_expired_temp_files", lambda: 0)
    captured = {}

    def fake_run_analysis(path, clusters, index_type, band_a, band_b):
        captured.update(
            path=path, clusters=clusters, index_type=index_type,
            band_a=band_a, band_b=band_b,
        )
        archive = tmp_path / "source-results.zip"
        with zipfile.ZipFile(archive, "w") as result:
            result.writestr("analysis_report.json", json.dumps({"analysis": {}}))
        return Image.new("RGB", (2, 2)), Image.new("RGB", (2, 2)), None, None, str(archive), json.dumps({"analysis": {}})

    monkeypatch.setattr(services.core, "run_analysis", fake_run_analysis)
    *_, archive_path, report = services.analyze_upload(
        str(source), n_clusters=5, index_type="Nenhum", band_a=None, band_b=None
    )
    try:
        assert captured == {
            "path": str(source), "clusters": 5, "index_type": None,
            "band_a": None, "band_b": None,
        }
        assert json.loads(report)["analysis"] == {}
    finally:
        Path(archive_path).unlink(missing_ok=True)


def test_real_upload_flow_returns_results_and_report(tmp_path):
    source = tmp_path / "scene.png"
    image = Image.new("RGB", (48, 48))
    colors = ((20, 100, 180), (40, 190, 70), (220, 150, 40), (160, 50, 100))
    image.putdata([colors[(x // 24) + 2 * (y // 24)] for y in range(48) for x in range(48)])
    image.save(source)

    original, overlay, index, archive, report = services.analyze_upload(source, n_clusters=4)
    try:
        assert original.size == overlay.size == (48, 48)
        assert index is None
        with zipfile.ZipFile(archive) as result:
            assert json.loads(result.read("analysis_report.json")) == json.loads(report)
    finally:
        Path(archive).unlink(missing_ok=True)


def test_invalid_forest_codes_have_actionable_error(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(services, "validate_upload", lambda _path, **_kwargs: tmp_path / "map.tif")
    with pytest.raises(ValueError, match="códigos inteiros separados por vírgula"):
        services.validate_mapbiomas("mask", "before", "after", "a, 3")
