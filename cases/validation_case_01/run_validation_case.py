#!/usr/bin/env python3
"""Territorial case runner with public STAC acquisition and explicit offline fallback."""
import argparse
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from aurora_xai.cli import analyze
from aurora_xai.provenance import canonical_hash
from fetch_stac_scene import fetch_scene

def make_fixture(path):
    rng = np.random.default_rng(20261213)
    data = rng.uniform(.08, .7, (5, 128, 128)).astype("float32")
    data[2, 24:96, 24:96] = .78
    with rasterio.open(path, "w", driver="GTiff", height=128, width=128, count=5,
                       dtype="float32", crs="EPSG:31983",
                       transform=from_origin(600000, 7800000, 10, 10)) as ds:
        ds.write(data)
        ds.update_tags(DATA_STATUS="SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE",
                      AREA="Synthetic fixture; not geolocated to Boca da Mata or Brumadinho")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input")
    parser.add_argument("--fetch-stac", action="store_true",
                        help="Busca uma pequena AOI Sentinel-2 L2A pública via Earth Search STAC.")
    parser.add_argument("--allow-synthetic-fallback", action="store_true",
                        help="Autoriza fixture sintética somente se a busca STAC falhar.")
    parser.add_argument("--output", default="cases/validation_case_01/outputs/report.json")
    args = parser.parse_args()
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
                raise SystemExit(f"STAC indisponível: {exc}. Use --allow-synthetic-fallback apenas para teste de software.")
            source = output.parent / "synthetic_fixture.tif"
            make_fixture(source)
            status = "SYNTHETIC_TEST_FIXTURE_FALLBACK_NOT_SATELLITE"
    elif args.allow_synthetic_fallback:
        source = output.parent / "synthetic_fixture.tif"
        make_fixture(source)
        status = "SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE"
    else:
        raise SystemExit("Use --input <GeoTIFF>, --fetch-stac ou --allow-synthetic-fallback.")
    report = analyze(source, output, {"red": 1, "green": 2, "nir": 3, "swir1": 4, "swir2": 5}, 4)
    report["case_metadata"] = {
        "area_of_interest": "Brumadinho, MG (AOI STAC aproximada; verificar bounds/CRS antes de interpretação)",
        "source_status": status,
        "stac_item": stac_metadata
    }
    report["provenance"].pop("report_content_sha256", None)
    stable = {key: value for key, value in report.items() if key != "generated_at_utc"}
    report["provenance"]["report_content_sha256"] = canonical_hash(stable)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    summary = output.with_suffix(".md")
    summary.write_text(
        "# Caso de validação 01\n\n"
        + f"- Fonte: {status}\n- Entrada: {source}\n"
        + f"- SHA-256: {report['provenance']['input_sha256']}\n"
        + f"- Hash do relatório: {report['provenance']['report_content_sha256']}\n"
        + f"- Item STAC: {(stac_metadata or {}).get('item_id', 'não aplicável')}\n\n"
        + "A aquisição STAC comprova origem do asset, não acurácia ambiental. "
        + "Fixture sintética não é evidência territorial. Referência independente ainda é necessária.\n"
    )

if __name__ == "__main__":
    main()
