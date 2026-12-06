#!/usr/bin/env python3
"""Reproducible MapBiomas land-cover change evidence from two GeoTIFF years."""
from __future__ import annotations
import argparse, csv, hashlib, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
import rasterio
from pyproj import CRS as PyprojCRS, Geod
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT

LEGEND={3:"Formacao Florestal",4:"Formacao Savanica",5:"Mangue",6:"Floresta Alagavel",7:"Savana Alagada beta",9:"Silvicultura",11:"Campo Alagado",12:"Formacao Campestre",15:"Pastagem",20:"Cana",21:"Mosaico de Usos",23:"Praia Duna Areal",24:"Area Urbanizada",25:"Outras Areas nao Vegetadas",29:"Afloramento Rochoso",30:"Mineracao",31:"Aquicultura",32:"Apicum",33:"Rio Lago Oceano",35:"Dende",39:"Soja",40:"Arroz",41:"Outras Lavouras Temporarias",46:"Cafe",47:"Citrus",48:"Outras Lavouras Perenes",49:"Restinga Arborea",50:"Restinga Herbacea",62:"Algodao beta",75:"Usina Fotovoltaica",77:"Formacao Herbacea Arbustiva",84:"Marisma beta",91:"Parque Eolico beta"}
CITATION="Projeto MapBiomas – Coleção 11 da Série Anual de Mapas de Cobertura e Uso da Terra do Brasil. https://brasil.mapbiomas.org/ ; IDE-Sisema/MG, CC BY 4.0."

def file_hash(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def pixel_area_ha(ds):
    t,crs=ds.transform,ds.crs
    if crs is None: raise ValueError("Raster sem CRS.")
    if not math.isclose(t.b,0,abs_tol=1e-12) or not math.isclose(t.d,0,abs_tol=1e-12):
        raise ValueError("Raster rotacionado: normalize a grade antes da análise.")
    if crs.is_geographic:
        ell=PyprojCRS.from_wkt(crs.to_wkt()).ellipsoid; geod=Geod(a=ell.semi_major_metre,rf=ell.inverse_flattening)
        result=np.empty(ds.height,dtype=np.float64)
        for row in range(ds.height):
            x0,y0=t*(0,row); x1,y1=t*(1,row); x2,y2=t*(1,row+1); x3,y3=t*(0,row+1)
            area,_=geod.polygon_area_perimeter([x0,x1,x2,x3],[y0,y1,y2,y3])
            result[row]=abs(area)/10000
        return result
    axes=crs.axis_info
    if not axes or not axes[0].unit_conversion_factor: raise ValueError("Unidade linear do CRS desconhecida.")
    factor=float(axes[0].unit_conversion_factor)
    area=abs(t.a*t.e-t.b*t.d)*factor*factor/10000
    return np.full(ds.height,area,dtype=np.float64)

def analyze(year_a,year_b,path_a,path_b,out_dir):
    path_a,path_b,out_dir=Path(path_a),Path(path_b),Path(out_dir); out_dir.mkdir(parents=True,exist_ok=True)
    area_a,area_b=defaultdict(float),defaultdict(float); transitions=defaultdict(float)
    valid_pixels=nodata_pixels=changed_pixels=0; valid_area=changed_area=0.0
    with rasterio.open(path_a) as a,rasterio.open(path_b) as bsrc:
        if a.count!=1 or bsrc.count!=1: raise ValueError("Cada GeoTIFF deve conter exatamente uma banda.")
        if a.crs is None or bsrc.crs is None: raise ValueError("Os dois GeoTIFFs precisam declarar CRS.")
        if a.width<1 or a.height<1: raise ValueError("Raster vazio.")
        with WarpedVRT(bsrc,crs=a.crs,transform=a.transform,width=a.width,height=a.height,resampling=Resampling.nearest,nodata=bsrc.nodata) as b:
            row_area=pixel_area_ha(a)
            for _,window in a.block_windows(1):
                am=a.read(1,window=window,masked=True); bm=b.read(1,window=window,masked=True)
                av,bv=np.asarray(am.data),np.asarray(bm.data)
                valid=~(np.ma.getmaskarray(am)|np.ma.getmaskarray(bm))
                if np.issubdtype(av.dtype,np.number): valid &= np.isfinite(av)
                if np.issubdtype(bv.dtype,np.number): valid &= np.isfinite(bv)
                # MapBiomas class 0 is unclassified/no data even when GeoTIFF metadata omits NoData.
                valid &= (av != 0) & (bv != 0)
                nodata_pixels+=int(valid.size-valid.sum()); row0=int(window.row_off)
                for r in range(valid.shape[0]):
                    mask=valid[r]
                    if not mask.any(): continue
                    x,y=av[r][mask].astype(np.int64),bv[r][mask].astype(np.int64); weight=float(row_area[row0+r])
                    u,c=np.unique(x,return_counts=True)
                    for cls,n in zip(u,c): area_a[int(cls)]+=int(n)*weight
                    pairs,counts=np.unique(np.column_stack((x,y)),axis=0,return_counts=True)
                    for pair,n in zip(pairs,counts): transitions[(int(pair[0]),int(pair[1]))]+=int(n)*weight
                    n=int(mask.sum()); changed=int(np.count_nonzero(x!=y))
                    valid_pixels+=n; valid_area+=n*weight; changed_pixels+=changed; changed_area+=changed*weight
        grid={"width":a.width,"height":a.height,"crs":a.crs.to_string(),"transform":list(a.transform),"resolution":list(a.res),"nodata":a.nodata}
    for (_,dst),ha in transitions.items(): area_b[dst]+=ha
    with (out_dir/"class_area_ha.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["year","class_code","class_name","area_ha"])
        for year,areas in ((year_a,area_a),(year_b,area_b)):
            for cls,ha in sorted(areas.items()): w.writerow([year,cls,LEGEND.get(cls,"Classe nao catalogada"),f"{ha:.6f}"])
    with (out_dir/"transitions_ha.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["from_year","to_year","from_class","from_name","to_class","to_name","area_ha"])
        for (src,dst),ha in sorted(transitions.items()): w.writerow([year_a,year_b,src,LEGEND.get(src,"Classe nao catalogada"),dst,LEGEND.get(dst,"Classe nao catalogada"),f"{ha:.6f}"])
    report={"study_id":"aurora-mg-001","analysis_type":"observed_change_in_reference_land_cover_maps","status":"computed_from_supplied_rasters","years":[year_a,year_b],"source":"MapBiomas Collection 11, 30 m","citation":CITATION,"valid_pixels":valid_pixels,"ignored_or_nodata_pixels":nodata_pixels,"valid_area_ha":round(valid_area,6),"changed_pixels":changed_pixels,"changed_area_ha":round(changed_area,6),"changed_share_of_valid_area":round(changed_area/valid_area,8) if valid_area else None,"inputs":[{"year":year_a,"file":path_a.name,"sha256":file_hash(path_a)},{"year":year_b,"file":path_b.name,"sha256":file_hash(path_b)}],"grid":grid,"outputs":["class_area_ha.csv","transitions_ha.csv"],"method":"Categorical alignment by nearest-neighbour. Geographic pixel area weighted geodesically by row; projected pixel area derived from CRS units.","limitations":["This describes change between reference maps; it is not an Aurora accuracy score.","MapBiomas is not field ground truth.","Independent model accuracy requires a probability-based spatially independent reference sample.","Differences may include thematic classification uncertainty and methodology effects.","No causal environmental impact is inferred."]}
    (out_dir/"environmental_evidence_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--year-a",type=int,default=2020); p.add_argument("--year-b",type=int,default=2025)
    p.add_argument("--raster-a",required=True); p.add_argument("--raster-b",required=True); p.add_argument("--output",default="evidence/minas-gerais")
    a=p.parse_args(); print(json.dumps(analyze(a.year_a,a.year_b,a.raster_a,a.raster_b,a.output),ensure_ascii=False,indent=2))
if __name__=="__main__": main()
