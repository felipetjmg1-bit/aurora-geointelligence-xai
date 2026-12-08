"""Service layer coordinating the existing CPU-first Aurora modules."""
from __future__ import annotations
import json
import os
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from . import core
from .data_catalog import search_sentinel2_l2a
from .environmental_evidence import inspect_raster, run_change_detection
from .environmental_evidence import run_sentinel2_ndvi_change as _run_sentinel2_ndvi_change
from .environmental_validation import evaluate_change_against_reference
from .security import (cleanup_expired_temp_files, governance_notice, sanitize_report_metadata,
    validate_public_https_url, validate_upload)
from .sentinel2_ingest import build_sentinel2_stack

def _redaction_enabled() -> bool:
    return os.getenv("AURORA_REDACT_REPORT_METADATA", "0").strip().lower() in {"1", "true", "yes", "on"}

def _report_json(report: dict[str, Any], *, redact_metadata: bool | None = None) -> str:
    if redact_metadata is None:
        redact_metadata = _redaction_enabled()
    output = sanitize_report_metadata(report, enabled=redact_metadata)
    output["governance_notice"] = governance_notice()
    return json.dumps(output, ensure_ascii=False, indent=2)


def _display_json(report: dict[str, Any], *, redact_metadata: bool | None = None) -> str:
    """On-screen JSON: same structure/metrics, bulky lists and long strings
    compacted. Full fidelity stays in the downloadable artifacts."""
    return _report_json(_compact_for_display(report), redact_metadata=redact_metadata)


def _compact_for_display(value: Any, depth: int = 0) -> Any:
    """Shrink bulky report sections for on-screen display.

    Scalars and short strings pass through untouched; long lists keep their
    first items plus an item count, and long strings are truncated with a
    note. The full report remains available in downloaded artifacts.
    """
    if depth > 6:
        return "..."
    if isinstance(value, dict):
        return {k: _compact_for_display(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        if len(value) > 8:
            kept = [_compact_for_display(v, depth + 1) for v in value[:5]]
            return kept + [f"... +{len(value) - 5} itens (relatório completo no pacote baixável)"]
        return [_compact_for_display(v, depth + 1) for v in value]
    if isinstance(value, str) and len(value) > 300:
        return value[:300] + "... (truncado — completo no pacote baixável)"
    return value

def _temporary_path(prefix: str, suffix: str) -> str:
    fd, name = tempfile.mkstemp(prefix=prefix, suffix=suffix)
    os.close(fd)
    Path(name).unlink(missing_ok=True)
    return name

def analyze_upload(path, n_clusters=5, index_type=None, band_a=None, band_b=None):
    cleanup_expired_temp_files()
    source = validate_upload(path)
    original, overlay, index_image, archive_path, report_json = core.run_analysis(
        str(source), int(n_clusters), index_type or None,
        int(band_a) if band_a is not None else None,
        int(band_b) if band_b is not None else None,
    )
    report = json.loads(report_json)
    final_report_json = _report_json(report)
    # Keep the report shown in Gradio identical to the report inside the ZIP.
    fd, final_archive = tempfile.mkstemp(prefix="aurora-analysis-package-", suffix=".zip")
    os.close(fd)
    try:
        with zipfile.ZipFile(archive_path, "r") as source_zip, zipfile.ZipFile(
            final_archive, "w", compression=zipfile.ZIP_DEFLATED
        ) as target_zip:
            for item in source_zip.infolist():
                if item.filename != "analysis_report.json":
                    target_zip.writestr(item, source_zip.read(item.filename))
            target_zip.writestr("analysis_report.json", final_report_json)
        Path(archive_path).unlink(missing_ok=True)
    except Exception:
        Path(final_archive).unlink(missing_ok=True)
        raise
    return original, overlay, index_image, final_archive, final_report_json

def inspect_environment(path, *, redact_metadata=False):
    cleanup_expired_temp_files()
    source = validate_upload(path, raster_only=True)
    return _display_json(inspect_raster(source), redact_metadata=redact_metadata)

def compare_environment(before_path, after_path, threshold, *, band=1):
    before = validate_upload(before_path, raster_only=True)
    after = validate_upload(after_path, raster_only=True)
    delta_path = _temporary_path("aurora_delta_", ".tif")
    mask_path = _temporary_path("aurora_mask_", ".tif")
    try:
        report = run_change_detection(before, after, delta_path, mask_path,
            threshold=float(threshold), band=int(band))
        return _display_json(report), delta_path, mask_path
    except Exception:
        Path(delta_path).unlink(missing_ok=True)
        Path(mask_path).unlink(missing_ok=True)
        raise

def monitor_sentinel2(before_path, after_path, red_band, nir_band, scl_band, threshold):
    before = validate_upload(before_path, raster_only=True)
    after = validate_upload(after_path, raster_only=True)
    names = ("ndvi_before", "ndvi_after", "ndvi_delta", "ndvi_decline_mask")
    outputs = [_temporary_path("aurora_" + name + "_", ".tif") for name in names]
    try:
        report = _run_sentinel2_ndvi_change(before, after, *outputs,
            red_band=int(red_band), nir_band=int(nir_band),
            scl_band=int(scl_band) if scl_band else None,
            ndvi_drop_threshold=float(threshold))
        return _display_json(report), *outputs
    except Exception:
        for output in outputs:
            Path(output).unlink(missing_ok=True)
        raise

def discover_sentinel2(west, south, east, north, start_date, end_date, max_cloud, limit):
    validate_public_https_url("https://earth-search.aws.element84.com/v1/search")
    return search_sentinel2_l2a((west, south, east, north), start_date, end_date,
        max_cloud_cover=float(max_cloud), limit=int(limit))

def assemble_sentinel2_assets(red_href, nir_href, scl_href):
    if not all((red_href, nir_href, scl_href)):
        raise ValueError("Informe os links HTTPS dos assets B04, B08 e SCL.")
    urls = [validate_public_https_url(href) for href in (red_href, nir_href, scl_href)]
    output_path = _temporary_path("aurora_sentinel2_stack_", ".tif")
    try:
        report = build_sentinel2_stack(*urls, output_path)
        return _display_json(report), output_path
    except Exception:
        Path(output_path).unlink(missing_ok=True)
        raise

def validate_mapbiomas(predicted, reference_before, reference_after, forest_codes):
    paths = [validate_upload(predicted, raster_only=True),
        validate_upload(reference_before, raster_only=True),
        validate_upload(reference_after, raster_only=True)]
    codes = tuple(sorted({int(v.strip()) for v in str(forest_codes).split(",") if v.strip()}))
    if not codes:
        raise ValueError("Informe ao menos um código de classe florestal.")
    return _display_json(evaluate_change_against_reference(*paths, forest_class_codes=codes))

# Names retained for a low-risk migration of the current Gradio callback layer.
run_analysis = analyze_upload
run_change_detection_service = compare_environment
run_sentinel2_ndvi_change = monitor_sentinel2
search_sentinel2_l2a_service = discover_sentinel2
build_sentinel2_stack_service = assemble_sentinel2_assets
evaluate_change_against_reference_service = validate_mapbiomas
