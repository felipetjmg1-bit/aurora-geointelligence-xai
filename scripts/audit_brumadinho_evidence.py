#!/usr/bin/env python3
"""Offline integrity and quality audit for a Brumadinho processing artifact.

This validates file integrity, raster metadata, masks, value ranges and temporal
pairing. It does not certify scientific accuracy or approve a scene mask.
"""
from __future__ import annotations
import argparse, csv, hashlib, json
from datetime import date
from pathlib import Path
import numpy as np
import rasterio


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_raster(path: Path) -> dict:
    with rasterio.open(path) as src:
        valid_count = nodata_count = 0
        vmin, vmax = float("inf"), float("-inf")
        total = src.width * src.height
        for _, window in src.block_windows(1):
            a = src.read(1, window=window, masked=True)
            mask = ~np.ma.getmaskarray(a)
            vals = np.asarray(a.data)[mask]
            if vals.size:
                valid_count += int(vals.size)
                vmin = min(vmin, float(np.nanmin(vals)))
                vmax = max(vmax, float(np.nanmax(vals)))
            nodata_count += int(mask.size - mask.sum())
        if valid_count == 0:
            vmin = vmax = None
        return {
            "file": path.name, "sha256": sha256(path), "driver": src.driver,
            "width": src.width, "height": src.height, "bands": src.count,
            "dtype": list(src.dtypes), "crs": str(src.crs) if src.crs else None,
            "transform": list(src.transform)[:6], "bounds": list(src.bounds),
            "resolution": list(src.res), "nodata": src.nodata,
            "valid_pixels": valid_count, "nodata_pixels": nodata_count,
            "valid_fraction": valid_count / total if total else 0,
            "min_valid_value": vmin, "max_valid_value": vmax,
            "tiled": bool(src.is_tiled),
            "compression": src.compression.value if src.compression else None,
        }


def same_grid(a: dict, b: dict) -> bool:
    return (a["width"], a["height"], a["crs"], a["transform"]) == (
        b["width"], b["height"], b["crs"], b["transform"]
    )


def run_audit(input_dir: str | Path, output_json: str | Path) -> dict:
    root, out = Path(input_dir), Path(output_json)
    report_path, scenes_path = root / "processing_report.json", root / "scene_metrics.csv"
    if not report_path.is_file() or not scenes_path.is_file():
        raise FileNotFoundError("Diretório precisa conter processing_report.json e scene_metrics.csv")
    processing = json.loads(report_path.read_text(encoding="utf-8"))
    rasters = sorted(root.glob("*.tif"))
    raster_reports = [inspect_raster(p) for p in rasters]
    by_name = {r["file"]: r for r in raster_reports}
    checks = []

    def check(name, passed, detail):
        checks.append({"check": name, "status": "PASS" if passed else "REVIEW", "detail": detail})

    check("geotiff_files_present", len(rasters) >= 8, f"{len(rasters)} GeoTIFF(s) inspecionados")
    check("all_rasters_have_crs", all(x["crs"] for x in raster_reports), "CRS declarado em todos os rasters")
    check("all_rasters_have_valid_pixels", all(x["valid_pixels"] > 0 for x in raster_reports), "Pixels válidos em todos os rasters")
    with scenes_path.open(encoding="utf-8", newline="") as stream:
        scene_rows = list(csv.DictReader(stream))
    scene_checks = []
    for row in scene_rows:
        fraction = float(row["valid_pixel_fraction_in_municipality"])
        scene_checks.append({
            "scene_id": row["scene_id"], "date": row["datetime"][:10],
            "valid_fraction": fraction,
            "catalog_cloud_cover_percent": float(row["catalog_cloud_cover_percent"]),
            "reported_quality_flag": row["quality_flag"],
            "coverage_screen": "ADEQUATE_COVERAGE_REQUIRES_MASK_REVIEW" if fraction >= 0.90 else "LOW_COVERAGE_REVIEW",
        })
    check("sentinel_scene_count", len(scene_rows) == 4, f"{len(scene_rows)} cenas; esperado 4 no piloto atual")
    check("sentinel_coverage_at_least_90pct", bool(scene_checks) and all(x["valid_fraction"] >= 0.90 for x in scene_checks), "Cobertura válida por cena >= 90%; não equivale a aprovação da máscara")

    pair_checks = []
    for tile in ("T23KNT", "T23KPT"):
        names = [n for n in by_name if n.startswith(f"ndvi_2024_{tile}_") or n.startswith(f"ndvi_2025_{tile}_") or n.startswith(f"ndvi_delta_2025_minus_2024_{tile}")]
        pair_ok = len(names) == 3 and all(same_grid(by_name[n], by_name[names[0]]) for n in names)
        pair_checks.append({"tile": tile, "files": names, "same_grid": pair_ok})
    check("ndvi_delta_grid_alignment", all(x["same_grid"] for x in pair_checks), "NDVI 2024, NDVI 2025 e delta devem compartilhar grade por tile")

    mb_names = ["mapbiomas_mg_2024_brumadinho.tif", "mapbiomas_mg_2025_brumadinho.tif"]
    mb_present = all(n in by_name for n in mb_names)
    mb_same = mb_present and same_grid(by_name[mb_names[0]], by_name[mb_names[1]])
    check("mapbiomas_year_grid_alignment", mb_same, "Grades anuais devem coincidir antes da comparação categórica")

    temporal = []
    for rec in processing.get("ndvi_comparisons", []):
        tile = rec.get("tile")
        rows = [x for x in scene_checks if tile in x["scene_id"]]
        dates = sorted(x["date"] for x in rows)
        gap = (date.fromisoformat(dates[1]) - date.fromisoformat(dates[0])).days if len(dates) == 2 else None
        temporal.append({"tile": tile, "acquisition_dates": dates, "day_gap": gap, "seasonal_comparability_review": gap is not None and gap <= 45})
    check("temporal_pairing", all(x["seasonal_comparability_review"] for x in temporal), "Diferença <=45 dias é apenas triagem; fenologia/clima ainda exigem controle")
    check("independent_reference_validation", False, "Não há máscara binária do Aurora congelada nem rótulos independentes neste artefato")
    technical_checks_pass = all(x["status"] == "PASS" for x in checks if x["check"] != "independent_reference_validation")
    result = {
        "schema_version": "1.0.0",
        "audit_type": "offline_processing_evidence_integrity_and_quality",
        "study_area": processing.get("study_area"),
        "source_processing_generated_at_utc": processing.get("generated_at_utc"),
        "audit_status": "PASS_WITH_SCIENTIFIC_REVIEW" if technical_checks_pass else "REVIEW_REQUIRED",
        "checks": checks, "sentinel_scenes": scene_checks, "temporal_pairing": temporal,
        "ndvi_grid_pair_checks": pair_checks, "mapbiomas_grid_same": mb_same,
        "raster_inventory": raster_reports,
        "scientific_limitations": [
            "A auditoria de integridade e grade não valida a exatidão temática dos mapas.",
            "Cobertura válida SCL não equivale a máscara visualmente aprovada.",
            "Datas sazonais diferentes podem alterar NDVI por fenologia, chuva e manejo.",
            "Transições MapBiomas são comparação temática, não verdade de campo.",
            "Validação independente requer produto-alvo binário congelado e referência externa interpretada por especialista."
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with out.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["check", "status", "detail"])
        writer.writeheader()
        writer.writerows(checks)
    return result


def main():
    parser = argparse.ArgumentParser(description="Auditoria offline dos artefatos de Brumadinho")
    parser.add_argument("artifact_dir")
    parser.add_argument("--output", default="brumadinho_evidence_audit.json")
    args = parser.parse_args()
    print(json.dumps(run_audit(args.artifact_dir, args.output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
