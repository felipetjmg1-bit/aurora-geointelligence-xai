#!/usr/bin/env python3
"""Offline integrity and quality audit for Brumadinho processing artifacts."""
from __future__ import annotations
import argparse, csv, hashlib, json
from datetime import date
from pathlib import Path
import numpy as np
import rasterio


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inspect_raster(path: Path) -> dict:
    with rasterio.open(path) as src:
        valid = nodata = 0
        minimum, maximum = float("inf"), float("-inf")
        total = src.width * src.height
        for _, window in src.block_windows(1):
            data = src.read(1, window=window, masked=True)
            mask = ~np.ma.getmaskarray(data)
            values = np.asarray(data.data)[mask]
            if values.size:
                valid += int(values.size)
                minimum = min(minimum, float(np.nanmin(values)))
                maximum = max(maximum, float(np.nanmax(values)))
            nodata += int(mask.size - mask.sum())
        if not valid:
            minimum = maximum = None
        return {
            "file": path.name, "sha256": sha256(path), "driver": src.driver,
            "width": src.width, "height": src.height, "bands": src.count,
            "dtype": list(src.dtypes), "crs": str(src.crs) if src.crs else None,
            "transform": list(src.transform)[:6], "bounds": list(src.bounds),
            "resolution": list(src.res), "nodata": src.nodata,
            "valid_pixels": valid, "nodata_pixels": nodata,
            "valid_fraction": valid / total if total else 0,
            "min_valid_value": minimum, "max_valid_value": maximum,
            "compression": src.compression.value if src.compression else None,
        }


def same_grid(a: dict, b: dict) -> bool:
    return (a["width"], a["height"], a["crs"], a["transform"]) == (
        b["width"], b["height"], b["crs"], b["transform"]
    )


def seasonal_day_gap(date_a: str, date_b: str) -> int:
    """Compare day-of-year, not elapsed days between different years."""
    a, b = date.fromisoformat(date_a), date.fromisoformat(date_b)
    raw = abs(a.timetuple().tm_yday - b.timetuple().tm_yday)
    return min(raw, 366 - raw)


def run_audit(input_dir: str | Path, output_json: str | Path) -> dict:
    root, output = Path(input_dir), Path(output_json)
    report_path, scenes_path = root / "processing_report.json", root / "scene_metrics.csv"
    if not report_path.is_file() or not scenes_path.is_file():
        raise FileNotFoundError("Diretório precisa conter processing_report.json e scene_metrics.csv")
    processing = json.loads(report_path.read_text(encoding="utf-8"))
    rasters = sorted(root.glob("*.tif"))
    inventory = [inspect_raster(path) for path in rasters]
    by_name = {item["file"]: item for item in inventory}
    checks = []

    def add(name, passed, detail):
        checks.append({"check": name, "status": "PASS" if passed else "REVIEW", "detail": detail})

    add("geotiff_files_present", len(rasters) >= 8, f"{len(rasters)} GeoTIFF(s) inspecionados")
    add("all_rasters_have_crs", all(item["crs"] for item in inventory), "CRS declarado em todos os rasters")
    add("all_rasters_have_valid_pixels", all(item["valid_pixels"] > 0 for item in inventory), "Pixels válidos em todos os rasters")
    with scenes_path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    scenes = []
    for row in rows:
        fraction = float(row["valid_pixel_fraction_in_municipality"])
        scenes.append({
            "scene_id": row["scene_id"], "date": row["datetime"][:10],
            "valid_fraction": fraction,
            "catalog_cloud_cover_percent": float(row["catalog_cloud_cover_percent"]),
            "reported_quality_flag": row["quality_flag"],
            "coverage_screen": "ADEQUATE_COVERAGE_REQUIRES_MASK_REVIEW" if fraction >= .90 else "LOW_COVERAGE_REVIEW",
        })
    add("sentinel_scene_count", len(rows) == 4, f"{len(rows)} cenas; esperado 4 no piloto atual")
    add("sentinel_coverage_at_least_90pct", bool(scenes) and all(x["valid_fraction"] >= .90 for x in scenes),
        "Cobertura SCL válida >= 90%; não equivale a aprovação visual da máscara")

    grid_pairs = []
    for tile in ("T23KNT", "T23KPT"):
        names = [name for name in by_name if
                 name.startswith(f"ndvi_2024_{tile}_") or
                 name.startswith(f"ndvi_2025_{tile}_") or
                 name.startswith(f"ndvi_delta_2025_minus_2024_{tile}")]
        aligned = len(names) == 3 and all(same_grid(by_name[name], by_name[names[0]]) for name in names)
        grid_pairs.append({"tile": tile, "files": names, "same_grid": aligned})
    add("ndvi_delta_grid_alignment", all(x["same_grid"] for x in grid_pairs),
        "NDVI 2024, NDVI 2025 e delta compartilham grade por tile")

    mb_names = ("mapbiomas_mg_2024_brumadinho.tif", "mapbiomas_mg_2025_brumadinho.tif")
    mb_present = all(name in by_name for name in mb_names)
    mb_aligned = mb_present and same_grid(by_name[mb_names[0]], by_name[mb_names[1]])
    add("mapbiomas_year_grid_alignment", mb_aligned, "Grades anuais coincidem antes da comparação categórica")

    temporal = []
    for record in processing.get("ndvi_comparisons", []):
        tile = record.get("tile")
        dates = sorted(item["date"] for item in scenes if tile in item["scene_id"])
        elapsed = (date.fromisoformat(dates[1]) - date.fromisoformat(dates[0])).days if len(dates) == 2 else None
        seasonal = seasonal_day_gap(*dates) if len(dates) == 2 else None
        temporal.append({"tile": tile, "acquisition_dates": dates, "elapsed_days": elapsed,
                         "day_of_year_gap": seasonal,
                         "seasonal_comparability_review": seasonal is not None and seasonal <= 45})
    add("temporal_pairing", bool(temporal) and all(x["seasonal_comparability_review"] for x in temporal),
        "Diferença de dia-do-ano <=45 dias é triagem; clima/fenologia ainda exigem controle")
    add("independent_reference_validation", False,
        "Não há máscara binária do Aurora congelada nem rótulos independentes neste artefato")
    technical_pass = all(x["status"] == "PASS" for x in checks if x["check"] != "independent_reference_validation")
    result = {
        "schema_version": "1.0.0", "audit_type": "offline_processing_evidence_integrity_and_quality",
        "study_area": processing.get("study_area"),
        "source_processing_generated_at_utc": processing.get("generated_at_utc"),
        "audit_status": "PASS_WITH_SCIENTIFIC_REVIEW" if technical_pass else "REVIEW_REQUIRED",
        "checks": checks, "sentinel_scenes": scenes, "temporal_pairing": temporal,
        "ndvi_grid_pair_checks": grid_pairs, "mapbiomas_grid_same": mb_aligned,
        "raster_inventory": inventory,
        "scientific_limitations": [
            "Integridade e alinhamento não validam exatidão temática.",
            "Cobertura SCL alta não equivale a máscara visualmente aprovada.",
            "Datas próximas no dia-do-ano não controlam clima, fenologia ou manejo.",
            "Transições MapBiomas são comparação temática, não verdade de campo.",
            "Validação independente requer produto binário congelado e referência externa interpretada por especialista.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    with output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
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
