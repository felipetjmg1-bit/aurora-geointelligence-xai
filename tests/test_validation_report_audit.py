import json

import numpy as np
import rasterio
from rasterio.transform import from_origin

from aurora_xai.provenance import canonical_hash
from scripts.audit_validation_report import audit_report


def _write_report(tmp_path):
    source = tmp_path / "source.tif"
    with rasterio.open(
        source, "w", driver="GTiff", height=8, width=8, count=1,
        dtype="uint8", crs="EPSG:31983", transform=from_origin(0, 80, 10, 10),
    ) as dataset:
        dataset.write(np.ones((1, 8, 8), dtype=np.uint8))
    import hashlib
    input_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    report = {
        "schema_version": "1.0.0",
        "generated_at_utc": "2026-12-23T00:00:00+00:00",
        "provenance": {"input_sha256": input_hash, "configuration_sha256": "a" * 64},
        "case_metadata": {
            "source_status": "PUBLIC_SENTINEL2_L2A_STAC_COG",
            "stac_item": {
                "item_id": "sentinel-test-item",
                "datetime": "2025-07-01T10:00:00Z",
                "collection": "sentinel-2-l2a",
                "scl_mask": {"applied": True},
            },
            "reference_status": "UNAVAILABLE",
            "reference_error": {"type": "RuntimeError", "message": "fixture"},
        },
    }
    report["provenance"]["report_content_sha256"] = canonical_hash(
        {key: value for key, value in report.items() if key != "generated_at_utc"}
    )
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    return report_path, source


def test_audit_accepts_valid_public_source_report_without_reference(tmp_path):
    report, source = _write_report(tmp_path)
    result = audit_report(report, source, require_public_sentinel2=True)
    assert result["status"] == "PASS"
    assert result["reference_status"] == "UNAVAILABLE"


def test_audit_rejects_source_hash_mismatch(tmp_path):
    report, source = _write_report(tmp_path)
    source.write_bytes(source.read_bytes() + b"changed")
    result = audit_report(report, source, require_public_sentinel2=True)
    assert result["status"] == "FAIL"
    assert any("does not match" in error for error in result["errors"])


def test_audit_rejects_synthetic_source_when_public_required(tmp_path):
    report, source = _write_report(tmp_path)
    data = json.loads(report.read_text())
    data["case_metadata"]["source_status"] = "SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE"
    data["provenance"].pop("report_content_sha256")
    data["provenance"]["report_content_sha256"] = canonical_hash(
        {key: value for key, value in data.items() if key != "generated_at_utc"}
    )
    report.write_text(json.dumps(data))
    result = audit_report(report, source, require_public_sentinel2=True)
    assert result["status"] == "FAIL"
    assert any("source_status" in error for error in result["errors"])
