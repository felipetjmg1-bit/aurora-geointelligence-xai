"""Command-line entry point."""
import argparse,json
from pathlib import Path
import numpy as np
from .config import AnalysisConfig
from .raster import read_scene
from .indices import calculate_indices
from .clustering import cluster_spectra
from .report import build_report
def analyze(input_path,output_path,band_map,clusters=5,resolution=10.0):
    config=AnalysisConfig(band_map=band_map,clusters=clusters,resolution_m=resolution).validate()
    bands,meta=read_scene(input_path,config.band_map,config.max_pixels); indices=calculate_indices(bands)
    matrix=np.column_stack([bands[k].reshape(-1) for k in config.band_map])
    labels,info=cluster_spectra(matrix,config.clusters,config.random_state)
    report=build_report(input_path,config,meta,bands,indices,labels,info)
    Path(output_path).parent.mkdir(parents=True,exist_ok=True)
    Path(output_path).write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n",encoding="utf-8")
    return report
def main(argv=None):
    parser=argparse.ArgumentParser(prog="aurora-xai"); sub=parser.add_subparsers(dest="command",required=True)
    cmd=sub.add_parser("analyze"); cmd.add_argument("--input",required=True); cmd.add_argument("--output",required=True)
    cmd.add_argument("--bands",default="red:1,green:2,nir:3,swir1:4,swir2:5"); cmd.add_argument("--clusters",type=int,default=5); cmd.add_argument("--resolution",type=float,default=10.0)
    args=parser.parse_args(argv); band_map={k:int(v) for k,v in (part.split(":") for part in args.bands.split(","))}
    report=analyze(args.input,args.output,band_map,args.clusters,args.resolution)
    print(json.dumps({"output":args.output,"report_sha256":report["provenance"]["report_content_sha256"]})); return 0
