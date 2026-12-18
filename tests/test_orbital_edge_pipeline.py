"""Regression tests for the Aurora Orbital X-37 edge pipeline."""
import hashlib
import json

import numpy as np
import pytest

from aurora_geointelligence.orbital_edge_pipeline import (
    _canonical_bytes, cloud_triage, run_pipeline, spectral_anomaly,
)


def test_synthetic_fallback_generates_traceable_artifacts(tmp_path):
    result = run_pipeline(output_dir=tmp_path, seed=91)
    package = json.loads((tmp_path / "alert_package.json").read_text(encoding="utf-8"))
    assert package["source"]["source_type"] == "synthetic_fallback"
    assert len(package["integrity"]["source_sha256"]) == 64
    assert len(package["integrity"]["payload_sha256"]) == 64
    check = dict(package)
    check["integrity"] = dict(package["integrity"], payload_sha256=None)
    assert hashlib.sha256(_canonical_bytes(check)).hexdigest() == package["integrity"]["payload_sha256"]
    assert (tmp_path / "xai_heatmap.pgm").is_file()
    assert (tmp_path / "xai_overlay.ppm").is_file()
    assert result["runtime"]["stage_timings_ms"]["total_ms"] >= 0


def test_fallback_source_is_deterministic():
    from aurora_geointelligence.orbital_edge_pipeline import _synthetic_scene
    a = _synthetic_scene(5)[2]
    b = _synthetic_scene(5)[2]
    assert a == b


def test_cloud_triage_flags_bright_neutral_scene():
    scene = np.full((16, 16, 3), 0.95, dtype=np.float32)
    assert cloud_triage(scene, 0.3)["discard_scene"] is True


def test_anomaly_map_has_expected_dimensions_and_bounded_scores():
    scene = np.full((20, 24, 4), 0.3, dtype=np.float32)
    scene[8:12, 8:12, 2] = 0.95
    score, details = spectral_anomaly(scene)
    assert score.shape == (20, 24)
    assert np.isfinite(score).all()
    assert 0 <= float(score.min()) <= float(score.max()) <= 1
    assert details["candidate_pixels"] > 0


def test_invalid_cloud_threshold_fails_fast(tmp_path):
    with pytest.raises(ValueError):
        run_pipeline(output_dir=tmp_path, cloud_threshold=1.2)


def test_npy_input_hashes_exact_file_bytes(tmp_path):
    from aurora_geointelligence.orbital_edge_pipeline import sha256_file
    source = tmp_path / "scene.npy"
    np.save(source, np.ones((12, 13, 3), dtype=np.float32))
    result = run_pipeline(source, tmp_path / "out")
    assert result["integrity"]["source_sha256"] == sha256_file(source)


def test_nodata_pixels_are_excluded_from_cloud_and_anomaly_statistics():
    scene = np.full((16, 16, 3), 0.25, dtype=np.float32)
    scene[:4, :, :] = np.nan
    quality = cloud_triage(scene, 0.3)
    score, details = spectral_anomaly(scene)
    assert quality["valid_pixel_fraction"] == 0.75
    assert np.isnan(score[:4, :]).all()
    assert details["valid_scored_pixels"] == 192
