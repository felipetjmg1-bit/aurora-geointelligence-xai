#!/usr/bin/env python3
"""Offline integrity audit for an Aurora territorial validation report."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from aurora_xai.provenance import canonical_hash


def _walk_finite(value: Any, path: str = "$") -> list[str]:
    errors: list[str] = []
    if isinstance(value, float) and not math.isfinite(value):
        errors.append(f"{path}: non-finite number")
    elif isinstance(value, dict):
        for key, item in value.items():
            errors.extend(_walk_finite(item, f"{path}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            errors.extend(_walk_finite(item, f"{path}[{index}]"))
    return errors


def audit_report(
    report_path: str | Path,
    source_path: str | Path | None = None,
    require_public_sentinel2: bool = False,
    require_reference: bool = False,
) -> dict[str, Any]:
    path = Path(report_path).expanduser().resolve(strict=True)
    report = json.loads(path.read_text(encoding="utf-8"))
    errors = _walk_finite(report)

    if report.get("schema_version") != "1.0.0":
        errors.append("schema_version: expected 1.0.0")

    provenance = report.get("provenance", {})
    expected_report_hash = provenance.get("report_content_sha256")
    stable = dict(report)
    stable.pop("generated_at_utc", None)
    stable_provenance = dict(provenance)
    stable_provenance.pop("report_content_sha256", None)
    stable["provenance"] = stable_provenance
    actual_report_hash = canonical_hash(stable)
    if expected_report_hash != actual_report_hash:
        errors.append("provenance.report_content_sha256: mismatch")

    input_hash = provenance.get("input_sha256")
    if not isinstance(input_hash, str) or len(input_hash) != 64:
        errors.append("provenance.input_sha256: missing or invalid SHA-256")

    if source_path is not None:
        source = Path(source_path).expanduser().resolve(strict=True)
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != input_hash:
            errors.append("provenance.input_sha256: does not match supplied source file")

    case = report.get("case_metadata", {})
    source_status = case.get("source_status")
    if require_public_sentinel2 and source_status != "PUBLIC_SENTINEL2_L2A_STAC_COG":
        errors.append(
            "case_metadata.source_status: expected PUBLIC_SENTINEL2_L2A_STAC_COG; "
            f"received {source_status!r}"
        )
    if source_status == "PUBLIC_SENTINEL2_L2A_STAC_COG":
        item = case.get("stac_item") or {}
        for field in ("item_id", "datetime", "collection"):
            if not item.get(field):
                errors.append(f"case_metadata.stac_item.{field}: missing")
        if item.get("scl_mask", {}).get("applied") is not True:
            errors.append("case_metadata.stac_item.scl_mask.applied: expected true")

    reference_status = case.get("reference_status", "NOT_RUN")
    validation = case.get("reference_validation")
    if require_reference and reference_status != "MAPBIOMAS_COLLECTION11_2025_CARTOGRAPHIC_COMPARISON":
        errors.append(
            "case_metadata.reference_status: MapBiomas cartographic comparison required; "
            f"received {reference_status!r}"
        )
    if reference_status == "MAPBIOMAS_COLLECTION11_2025_CARTOGRAPHIC_COMPARISON":
        if not isinstance(validation, dict):
            errors.append("case_metadata.reference_validation: missing")
        else:
            metrics = validation.get("metrics", {})
            for metric in ("overall_accuracy", "balanced_accuracy", "macro_f1"):
                value = metrics.get(metric)
                if not isinstance(value, (int, float)) or not 0 <= value <= 1:
                    errors.append(f"reference_validation.metrics.{metric}: invalid")
            split = validation.get("split", {})
            if not isinstance(split.get("evaluation_pixels"), int) or split["evaluation_pixels"] <= 0:
                errors.append("reference_validation.split.evaluation_pixels: must be positive")
            if validation.get("validation_type") != "SPATIAL_HOLDOUT_CARTOGRAPHIC_AGREEMENT_NOT_FIELD_TRUTH":
                errors.append("reference_validation.validation_type: missing cartographic limitation label")
    elif validation is not None:
        errors.append("reference_validation: metrics must not exist when reference is unavailable")

    return {
        "status": "PASS" if not errors else "FAIL",
        "report": str(path),
        "source_status": source_status,
        "reference_status": reference_status,
        "report_sha256": actual_report_hash,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", help="Validation report JSON")
    parser.add_argument("--source", help="Exact source raster used to create the report")
    parser.add_argument("--require-public-sentinel2", action="store_true")
    parser.add_argument("--require-reference", action="store_true")
    args = parser.parse_args()
    try:
        result = audit_report(
            args.report,
            args.source,
            args.require_public_sentinel2,
            args.require_reference,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
