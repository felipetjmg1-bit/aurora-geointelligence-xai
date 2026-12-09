from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scripts.analyze_minas_gerais_change import analyze

def write_raster(path: Path, data: np.ndarray, crs="EPSG:4674"):
    with rasterio.open(path,"w",driver="GTiff",width=data.shape[1],height=data.shape[0],count=1,dtype=data.dtype,crs=crs,transform=from_origin(-44,-19,0.00027,0.00027),nodata=0) as ds:
        ds.write(data,1)

def test_change_pipeline_outputs_auditable_files(tmp_path):
    a,b=tmp_path/"2020.tif",tmp_path/"2025.tif"
    write_raster(a,np.array([[3,3,15],[15,15,33]],dtype=np.uint8))
    write_raster(b,np.array([[3,15,15],[24,15,33]],dtype=np.uint8))
    report=analyze(2020,2025,a,b,tmp_path/"out")
    assert report["valid_pixels"]==6 and report["changed_pixels"]==2
    assert report["changed_area_ha"]>0 and len(report["inputs"][0]["sha256"])==64
    assert (tmp_path/"out"/"class_area_ha.csv").exists()
    assert (tmp_path/"out"/"transitions_ha.csv").exists()
    assert (tmp_path/"out"/"environmental_evidence_report.json").exists()
    assert "not an Aurora accuracy score" in report["limitations"][0]

def test_missing_crs_is_rejected(tmp_path):
    a,b=tmp_path/"a.tif",tmp_path/"b.tif"
    for p in (a,b):
        with rasterio.open(p,"w",driver="GTiff",width=2,height=2,count=1,dtype="uint8",transform=from_origin(0,2,1,1),nodata=0) as ds:
            ds.write(np.ones((2,2),dtype=np.uint8),1)
    try: analyze(2020,2025,a,b,tmp_path/"out")
    except ValueError as exc: assert "CRS" in str(exc)
    else: raise AssertionError("Expected missing CRS to be rejected")
