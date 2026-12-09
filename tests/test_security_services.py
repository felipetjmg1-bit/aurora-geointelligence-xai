from __future__ import annotations
import os
import socket
import time
from pathlib import Path
import pytest
from aurora_geointelligence import security
from aurora_geointelligence.security import cleanup_expired_temp_files, sanitize_report_metadata, validate_public_https_url, validate_upload

def test_upload_extension_and_size_are_checked(tmp_path, monkeypatch):
    good = tmp_path / "scene.tif"
    good.write_bytes(b"raster")
    monkeypatch.setenv("AURORA_MAX_UPLOAD_MB", "1")
    assert validate_upload(good, raster_only=True) == good.resolve()
    bad = tmp_path / "bad.exe"
    bad.write_bytes(b"x")
    with pytest.raises(ValueError, match="Extensão"):
        validate_upload(bad)

def test_upload_rejects_file_over_configured_limit(tmp_path, monkeypatch):
    path = tmp_path / "large.tif"
    path.write_bytes(b"x" * 20)
    monkeypatch.setattr(security, "max_upload_bytes", lambda: 10)
    with pytest.raises(ValueError, match="excede"):
        validate_upload(path, raster_only=True)

def test_https_url_allowlist_and_dns_public_check(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, None, ("8.8.8.8", 443))])
    assert validate_public_https_url("https://assets.example.org/file.tif",
        allowed_hosts=("assets.example.org",)).startswith("https://")
    with pytest.raises(ValueError, match="HTTPS"):
        validate_public_https_url("http://assets.example.org/file.tif", allowed_hosts=("assets.example.org",))
    with pytest.raises(ValueError, match="Host fora"):
        validate_public_https_url("https://evil.example/file.tif", allowed_hosts=("assets.example.org",))

def test_https_url_rejects_private_dns(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, None, ("127.0.0.1", 443))])
    with pytest.raises(ValueError, match="não pública"):
        validate_public_https_url("https://assets.example.org/file.tif", allowed_hosts=("assets.example.org",))

def test_report_metadata_redaction_is_opt_in():
    report = {"source": {"file_name": "scene.tif", "email": "person@example.org", "crs": "EPSG:4326"}}
    assert sanitize_report_metadata(report)["source"]["email"] == "person@example.org"
    result = sanitize_report_metadata(report, enabled=True)
    assert result["source"]["email"] == "[REDACTED]"
    assert result["source"]["crs"] == "EPSG:4326"

def test_cleanup_only_removes_old_aurora_files(tmp_path):
    stale, fresh, unrelated = (tmp_path / "aurora_old.tif", tmp_path / "aurora_new.tif", tmp_path / "other.tif")
    for item in (stale, fresh, unrelated):
        item.write_bytes(b"x")
    old = time.time() - 1000
    os.utime(stale, (old, old))
    assert cleanup_expired_temp_files(directory=tmp_path, max_age_seconds=500) == 1
    assert not stale.exists()
    assert fresh.exists() and unrelated.exists()

def test_analysis_service_embeds_governance_and_redacted_report(tmp_path, monkeypatch):
    import json
    import zipfile
    from PIL import Image
    from aurora_geointelligence import services

    source = tmp_path / "input.tif"
    source.write_bytes(b"input")
    archive = tmp_path / "core-output.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("analysis_report.json", "{}")
        bundle.writestr("derived.txt", "kept")
    report = {"input": {"file_name": "private-scene.tif", "email": "person@example.org"},
              "validation": {"scientific_accuracy_claimed": False}}
    monkeypatch.setattr(services, "validate_upload", lambda *a, **k: source)
    monkeypatch.setattr(services.core, "run_analysis", lambda *a, **k:
        (Image.new("RGB", (2, 2)), Image.new("RGB", (2, 2)), None, None, str(archive),
         json.dumps(report)))
    monkeypatch.setenv("AURORA_REDACT_REPORT_METADATA", "1")

    _, _, _, output_zip, report_json = services.analyze_upload(source)
    decoded = json.loads(report_json)
    assert decoded["input"]["file_name"] == "[REDACTED]"
    assert decoded["input"]["email"] == "[REDACTED]"
    assert "LGPD" in decoded["governance_notice"]
    with zipfile.ZipFile(output_zip) as bundle:
        embedded = json.loads(bundle.read("analysis_report.json"))
        assert embedded == decoded
        assert bundle.read("derived.txt") == b"kept"
