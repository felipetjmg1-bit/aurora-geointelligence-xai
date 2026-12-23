#!/usr/bin/env python3
"""Create an auditable intake manifest for the Minas Gerais pilot.

This command inventories files already acquired by the analyst. It does not
download data, reproject rasters, infer band semantics, or create labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import rasterio


def _snapshot_and_hash(source: Path, snapshot: Path) -> tuple[str, int]:
    """Copy a stable source snapshot and hash exactly the bytes copied."""
    before = source.stat()
    digest = hashlib.sha256()
    size = 0

    with source.open("rb") as input_stream, snapshot.open("wb") as output_stream:
        for chunk in iter(lambda: input_stream.read(1024 * 1024), b""):
            output_stream.write(chunk)
            digest.update(chunk)
            size += len(chunk)
        output_stream.flush()
        os.fsync(output_stream.fileno())

    after = source.stat()
    identity_before = (
        before.st_dev,
        before.st_ino,
        before.st_size,
        before.st_mtime_ns,
        before.st_ctime_ns,
    )
    identity_after = (
        after.st_dev,
        after.st_ino,
        after.st_size,
        after.st_mtime_ns,
        after.st_ctime_ns,
    )
    if identity_before != identity_after or size != after.st_size:
        raise ValueError(
            f"Arquivo de entrada alterado durante a leitura: {source}; "
            "nenhum manifesto foi produzido."
        )
    return digest.hexdigest(), size


def _has_valid_georeferencing(transform: Any) -> bool:
    """Reject Rasterio's identity fallback and singular/non-finite transforms."""
    coefficients = tuple(transform)[:6]
    if len(coefficients) != 6 or not all(
        math.isfinite(float(value)) for value in coefficients
    ):
        return False
    a, b, _, d, e, _ = coefficients
    determinant = a * e - b * d
    return (
        coefficients != (1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        and math.isfinite(determinant)
        and determinant != 0.0
    )


def inspect_raster(role: str, raw_path: str) -> dict[str, Any]:
    path = Path(raw_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{role}: arquivo não encontrado: {path}")
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"{role}: esperado arquivo regular GeoTIFF: {path}")
    if path.suffix.lower() not in {".tif", ".tiff"}:
        raise ValueError(f"{role}: esperado GeoTIFF (.tif/.tiff): {path.name}")

    with tempfile.TemporaryDirectory(prefix="aurora-intake-") as temporary_directory:
        snapshot = Path(temporary_directory) / "stable-input.tif"
        source_hash, file_size = _snapshot_and_hash(path, snapshot)

        # Explicit driver selection prevents GDAL from discovering VRT or other
        # indirect formats merely because the untrusted file has a .tif suffix.
        with rasterio.open(snapshot, driver="GTiff") as dataset:
            if dataset.driver != "GTiff":
                raise ValueError(
                    f"{role}: driver inválido ({dataset.driver}); esperado GTiff."
                )
            if dataset.width < 1 or dataset.height < 1 or dataset.count < 1:
                raise ValueError(f"{role}: raster sem dimensões/bandas válidas.")
            if dataset.crs is None:
                raise ValueError(
                    f"{role}: CRS ausente; não prossiga sem georreferenciamento."
                )
            if not _has_valid_georeferencing(dataset.transform):
                raise ValueError(
                    f"{role}: geotransformação ausente, identidade ou inválida; "
                    "o raster não possui posicionamento geográfico verificável."
                )

            return {
                "role": role,
                "file_name": path.name,
                "absolute_path": str(path),
                "file_size_bytes": file_size,
                "sha256": source_hash,
                "driver": dataset.driver,
                "width": dataset.width,
                "height": dataset.height,
                "band_count": dataset.count,
                "dtypes": list(dataset.dtypes),
                "crs": dataset.crs.to_string(),
                "transform": list(dataset.transform)[:6],
                "bounds": list(dataset.bounds),
                "resolution": list(dataset.res),
                "nodata": dataset.nodata,
                "band_descriptions": list(dataset.descriptions),
                "band_units": list(dataset.units),
                "scales": list(dataset.scales),
                "offsets": list(dataset.offsets),
                "tags": dataset.tags(),
                "band_tags": {
                    str(index): dataset.tags(index)
                    for index in range(1, dataset.count + 1)
                },
            }


def grid_signature(item: dict[str, Any]) -> tuple:
    return (
        item["width"],
        item["height"],
        item["crs"],
        tuple(item["transform"]),
    )


def _ensure_output_is_distinct(output: str, input_paths: list[str]) -> Path:
    destination = Path(output).expanduser().resolve()
    for raw_path in input_paths:
        source = Path(raw_path).expanduser().resolve()
        aliases = destination == source
        if not aliases and destination.exists() and source.exists():
            try:
                aliases = os.path.samefile(destination, source)
            except OSError:
                aliases = False
        if aliases:
            raise ValueError(
                f"O arquivo de saída ({destination}) coincide com um raster de entrada "
                f"({source}); escolha outro caminho para preservar os dados originais."
            )
    return destination


def build_manifest(
    sentinel2: str,
    reference_before: str,
    reference_after: str,
    output: str,
    study_id: str = "aurora-mg-001",
) -> dict[str, Any]:
    roles = [
        ("sentinel2_observation", sentinel2),
        ("mapbiomas_reference_before", reference_before),
        ("mapbiomas_reference_after", reference_after),
    ]
    destination = _ensure_output_is_distinct(output, [path for _, path in roles])
    rasters = [inspect_raster(role, path) for role, path in roles]
    signatures = [grid_signature(item) for item in rasters]
    same_grid = all(signature == signatures[0] for signature in signatures[1:])
    payload = {
        "schema_version": "1.0.0",
        "study_id": study_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "ready_for_analyst_review" if same_grid else "alignment_required",
        "study_area": "Minas Gerais, Brazil",
        "sources": {
            "land_cover_reference": "MapBiomas Brasil, Collection 11",
            "observation": (
                "Sentinel-2; exact product, tile and acquisition date must be recorded by analyst"
            ),
        },
        "rasters": rasters,
        "grid_check": {
            "all_inputs_exactly_aligned": same_grid,
            "comparison_fields": [
                "width",
                "height",
                "crs",
                "affine_transform",
            ],
            "note": (
                "Exact grid match is a technical prerequisite, not proof of "
                "temporal, thematic or scientific comparability."
            ),
        },
        "analyst_review_required": [
            "Confirm official source URL, product/collection, license and attribution for every file.",
            "Record Sentinel-2 product ID, sensing date, processing level, cloud mask and band mapping.",
            "Confirm MapBiomas legend version and the exact class codes for the research question.",
            "Check temporal comparability, NoData, scale/offset, CRS, resolution and resampling history.",
            "Use nearest-neighbour for categorical reference rasters when alignment is required.",
            "Freeze code, parameters and prediction before examining independent test labels.",
            "Do not describe MapBiomas agreement as field truth or independent validation.",
        ],
        "limitations": [
            "This utility inventories local files only; it does not download data.",
            "This utility does not reproject, resample, mask clouds, classify or generate reference labels.",
            "Matching grids do not establish independent reference data or scientific accuracy.",
        ],
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sentinel2",
        required=True,
        help="GeoTIFF multibanda Sentinel-2 já adquirido",
    )
    parser.add_argument(
        "--reference-before",
        required=True,
        help="GeoTIFF MapBiomas do ano inicial",
    )
    parser.add_argument(
        "--reference-after",
        required=True,
        help="GeoTIFF MapBiomas do ano final",
    )
    parser.add_argument(
        "--output",
        default="pilot-data/minas-gerais/intake-manifest.json",
    )
    parser.add_argument("--study-id", default="aurora-mg-001")
    args = parser.parse_args()
    try:
        result = build_manifest(
            args.sentinel2,
            args.reference_before,
            args.reference_after,
            args.output,
            args.study_id,
        )
    except (OSError, ValueError, rasterio.errors.RasterioError) as exc:
        parser.error(str(exc))
    print(
        json.dumps(
            {
                "status": result["status"],
                "manifest": str(Path(args.output)),
                "rasters": len(result["rasters"]),
                "all_inputs_exactly_aligned": result["grid_check"][
                    "all_inputs_exactly_aligned"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if result["status"] != "ready_for_analyst_review":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
