#!/usr/bin/env python3
"""Territorial case runner with public Sentinel-2 and optional MapBiomas reference."""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

from aurora_xai.cli import analyze
from aurora_xai.provenance import canonical_hash
from aurora_xai.reference_validation import validate_clusters_against_reference
from fetch_stac_scene import fetch_scene

BAND_MAP = {"red": 1, "green": 2, "nir": 3, "swir1": 4, "swir2": 5}
MAPBIOMAS_2025_URL = (
    "/vsicurl/https://storage.googleapis.com/mapbiomas-public/initiatives/brasil/"
    "collection11/lulc/coverage/brazil_coverage/brazil_coverage-col11_2025.tif"
)


def make_fixture(path):
    rng = np.random.default_rng(20261213)
    data = rng.uniform(.08, .7, (5, 128, 128)).astype("float32")
    data[2, 24:96, 24:96] = .78
    with rasterio.open(
        path, "w", driver="GTiff", height=128, width=128, count=5,
        dtype="float32", crs="EPSG:31983",
        transform=from_origin(600000, 7800000, 10, 10),
    ) as dataset:
        dataset.write(data)
        dataset.update_tags(
            DATA_STATUS="SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE",
            AREA="Synthetic fixture; not geolocated to Boca da Mata or Brumadinho",
        )


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input")
    parser.add_argument("--fetch-stac", action="store_true")
    parser.add_argument("--allow-synthetic-fallback", action="store_true")
    parser.add_argument("--mapbiomas-reference")
    parser.add_argument("--fetch-mapbiomas-reference", action="store_true")
    parser.add_argument(
        "--strict-reference", action="store_true",
        help="Encerra com erro se a comparação com a referência não puder ser concluída.",
    )
    parser.add_argument(
        "--output", default="cases/validation_case_01/outputs/report.json"
    )
    args = parser.parse_args(argv)
    if args.mapbiomas_reference and args.fetch_mapbiomas_reference:
        parser.error("Escolha --mapbiomas-reference OU --fetch-mapbiomas-reference.")
    if args.strict_reference and not (args.mapbiomas_reference or args.fetch_mapbiomas_reference):
        parser.error("--strict-reference requer um raster de referência.")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    stac_metadata = None
    if args.input:
        source = Path(args.input)
        status = "USER_SUPPLIED_DATA_NOT_INDEPENDENTLY_VERIFIED"
    elif args.fetch_stac:
        source = output.parent / "sentinel2_public_aoi.tif"
        try:
            stac_metadata = fetch_scene(source)
            status = "PUBLIC_SENTINEL2_L2A_STAC_COG"
        except Exception as exc:
            if not args.allow_synthetic_fallback:
                raise SystemExit(
                    f"STAC indisponível: {exc}. Use --allow-synthetic-fallback "
                    "apenas para teste de software."
                )
            source = output.parent / "synthetic_fixture.tif"
            make_fixture(source)
            status = "SYNTHETIC_TEST_FIXTURE_FALLBACK_NOT_SATELLITE"
    elif args.allow_synthetic_fallback:
        source = output.parent / "synthetic_fixture.tif"
        make_fixture(source)
        status = "SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE"
    else:
        raise SystemExit("Use --input <GeoTIFF>, --fetch-stac ou --allow-synthetic-fallback.")

    report = analyze(source, output, BAND_MAP, 4)
    report["case_metadata"] = {
        "area_of_interest": (
            "Brumadinho, MG (AOI STAC aproximada; conferir bounds/CRS)"
            if status == "PUBLIC_SENTINEL2_L2A_STAC_COG"
            else "Área definida pelos metadados espaciais do GeoTIFF de entrada"
        ),
        "source_status": status,
        "stac_item": stac_metadata,
        "reference_status": "NOT_RUN",
    }
    reference_path = args.mapbiomas_reference
    if args.fetch_mapbiomas_reference:
        reference_path = MAPBIOMAS_2025_URL
    reference_error = None
    if reference_path:
        if status.startswith("SYNTHETIC"):
            raise SystemExit(
                "Validação cartográfica recusada: fixture sintética não pode ser comparada "
                "como evidência territorial. Use Sentinel-2 real ou --input real."
            )
        try:
            validation = validate_clusters_against_reference(
                source, reference_path, BAND_MAP, clusters=4, random_state=42
            )
            report["case_metadata"]["reference_status"] = (
                "MAPBIOMAS_COLLECTION11_2025_CARTOGRAPHIC_COMPARISON"
            )
            report["case_metadata"]["reference_validation"] = validation
        except Exception as exc:
            reference_error = {"type": type(exc).__name__, "message": str(exc)}
            report["case_metadata"]["reference_status"] = "UNAVAILABLE"
            report["case_metadata"]["reference_error"] = reference_error

    report["provenance"].pop("report_content_sha256", None)
    stable = {key: value for key, value in report.items() if key != "generated_at_utc"}
    report["provenance"]["report_content_sha256"] = canonical_hash(stable)
    output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    validation_summary = ""
    if "reference_validation" in report["case_metadata"]:
        validation = report["case_metadata"]["reference_validation"]
        metrics = validation["metrics"]
        validation_summary = (
            "\n## Comparação cartográfica MapBiomas 2025\n\n"
            f"- Concordância global: {metrics['overall_accuracy']}\n"
            f"- Concordância balanceada: {metrics['balanced_accuracy']}\n"
            f"- Macro F1: {metrics['macro_f1']}\n"
            f"- Pixels de avaliação: {validation['split']['evaluation_pixels']}\n"
            "- Interpretação: concordância com produto cartográfico; não é verdade de campo.\n"
        )
    if reference_error:
        validation_summary = (
            "\n## Referência cartográfica indisponível\n\n"
            f"- Erro: {reference_error['type']}: {reference_error['message']}\n"
            "- Nenhuma métrica de referência foi calculada.\n"
        )
    output.with_suffix(".md").write_text(
        "# Caso de validação territorial 01\n\n"
        + f"- Fonte: {status}\n- Entrada: {source}\n"
        + f"- SHA-256: {report['provenance']['input_sha256']}\n"
        + f"- Hash do relatório: {report['provenance']['report_content_sha256']}\n"
        + f"- Item STAC: {(stac_metadata or {}).get('item_id', 'não aplicável')}\n"
        + validation_summary
        + "\nMapBiomas é referência cartográfica, não verdade de campo. "
        "Fixture sintética não é evidência territorial.\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(output), "source_status": status,
        "input_sha256": report["provenance"]["input_sha256"],
        "report_content_sha256": report["provenance"]["report_content_sha256"],
        "reference_status": report["case_metadata"]["reference_status"],
        "reference_error": reference_error,
    }, ensure_ascii=False))
    if args.strict_reference and reference_error:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
