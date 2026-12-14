#!/usr/bin/env python3
"""Measured CPU benchmark using deterministic synthetic spectral arrays."""
import json, platform, time, tracemalloc, os
from pathlib import Path
import numpy as np
from aurora_xai.indices import calculate_indices
from aurora_xai.clustering import cluster_spectra

def run():
    rows=[]
    for size in (256,512,1024):
        rng=np.random.default_rng(20261213+size)
        bands={k:rng.random((size,size),dtype=np.float32) for k in ("red","green","nir","swir1","swir2")}
        tracemalloc.start()
        start=time.perf_counter()
        idx=calculate_indices(bands)
        matrix=np.column_stack([bands[k].ravel() for k in bands])
        labels,_=cluster_spectra(matrix,5,42)
        elapsed=(time.perf_counter()-start)*1000
        _,peak=tracemalloc.get_traced_memory()
        tracemalloc.stop()
        area=(size*10/1000)**2
        rows.append({"tile_pixels":size,"latency_ms":round(elapsed,3),"tracemalloc_peak_mb":round(peak/1048576,3),"throughput_km2_min":round(area/(elapsed/60000),6),"pixels":int(labels.size),"valid_ndvi":int(np.isfinite(idx["NDVI"]).sum())})
    result={"benchmark":"Aurora CPU-first spectral indices and MiniBatchKMeans","generated_at_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"hardware":{"platform":platform.platform(),"processor":platform.processor(),"logical_cores":os.cpu_count()},"resolution_m":10,"data_kind":"synthetic deterministic arrays; not satellite observations","results":rows}
    base=Path(__file__).resolve().parent
    (base/"results.json").write_text(json.dumps(result,indent=2)+"\n")
    lines=["# Benchmarks CPU-first","","Medições reais do host atual. Dados sintéticos determinísticos, não cenas Sentinel-2.","",f"Hardware: {result['hardware']['platform']}; núcleos lógicos: {result['hardware']['logical_cores']}.","","| Tile | Latência (ms) | Pico tracemalloc (MB) | Throughput (km²/min) |","|---:|---:|---:|---:|"]
    lines += [f"| {r['tile_pixels']}×{r['tile_pixels']} | {r['latency_ms']} | {r['tracemalloc_peak_mb']} | {r['throughput_km2_min']} |" for r in rows]
    base.parent.joinpath("BENCHMARKS.md").write_text("\n".join(lines)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":
    run()
