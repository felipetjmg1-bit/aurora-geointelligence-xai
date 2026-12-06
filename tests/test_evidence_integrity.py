"""Tests for the evidence integrity manifest utility."""
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evidence_integrity.py"
SPEC = importlib.util.spec_from_file_location("evidence_integrity", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_manifest_round_trip_and_tamper_detection(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    report = evidence / "analysis_report.json"
    report.write_text(json.dumps({"status": "synthetic"}), encoding="utf-8")
    manifest_path = tmp_path / "analysis_report.integrity.json"

    manifest = MODULE.create_manifest(evidence, manifest_path)
    assert manifest["schema"] == "aurora-evidence-integrity/v1"
    assert MODULE.verify_manifest(evidence, manifest_path) == []

    report.write_text('{"status":"modified"}', encoding="utf-8")
    errors = MODULE.verify_manifest(evidence, manifest_path)
    assert any("SHA-256 divergente" in error for error in errors)


def test_manifest_rejects_path_traversal(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    manifest_path = tmp_path / "malicious.json"
    manifest_path.write_text(json.dumps({
        "schema": MODULE.SCHEMA_VERSION,
        "algorithm": "SHA-256",
        "files": [{"path": "../outside.txt", "size_bytes": 0, "sha256": "0" * 64}],
    }), encoding="utf-8")

    errors = MODULE.verify_manifest(evidence, manifest_path)
    assert any("Caminho inválido" in error for error in errors)


def test_manifest_must_be_outside_evidence_root(tmp_path):
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "report.txt").write_text("data", encoding="utf-8")
    try:
        MODULE.create_manifest(evidence, evidence / "manifest.json")
    except ValueError as exc:
        assert "fora" in str(exc)
    else:
        raise AssertionError("Expected manifest path validation to fail")
