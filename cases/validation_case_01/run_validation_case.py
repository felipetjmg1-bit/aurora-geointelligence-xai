#!/usr/bin/env python3
"""Territorial case runner. Synthetic mode is never represented as satellite data."""
import argparse,json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from aurora_xai.cli import analyze

def make_fixture(path):
    rng=np.random.default_rng(20261213)
    data=rng.uniform(.08,.7,(5,128,128)).astype("float32")
    data[2,24:96,24:96]=.78
    with rasterio.open(path,"w",driver="GTiff",height=128,width=128,count=5,dtype="float32",crs="EPSG:31983",transform=from_origin(600000,7800000,10,10)) as ds:
        ds.write(data)
        ds.update_tags(DATA_STATUS="SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE",AREA="Boca da Mata DF nominal reference only")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input")
    parser.add_argument("--output",default="cases/validation_case_01/outputs/report.json")
    parser.add_argument("--allow-synthetic",action="store_true")
    args=parser.parse_args()
    output=Path(args.output)
    output.parent.mkdir(parents=True,exist_ok=True)
    if args.input:
        source=Path(args.input)
        status="USER_SUPPLIED_DATA_NOT_INDEPENDENTLY_VERIFIED"
    elif args.allow_synthetic:
        source=output.parent/"synthetic_fixture.tif"
        make_fixture(source)
        status="SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE"
    else:
        raise SystemExit("Use --input <GeoTIFF> ou --allow-synthetic para teste offline.")
    report=analyze(source,output,{"red":1,"green":2,"nir":3,"swir1":4,"swir2":5},4)
    report["case_metadata"]={"area_of_interest":"Parque Distrital Boca da Mata, DF (referência nominal; cobertura do raster não verificada)","source_status":status}
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    summary=output.with_suffix(".md")
    summary.write_text("# Caso de validação 01\n\n"+f"- Fonte: {status}\n- Entrada: {source}\n- SHA-256: {report['provenance']['input_sha256']}\n\nFixture sintética não é evidência ambiental nem validação de satélite. Para validação relevante, fornecer cena real e referência independente.\n")
if __name__=="__main__":
    main()
