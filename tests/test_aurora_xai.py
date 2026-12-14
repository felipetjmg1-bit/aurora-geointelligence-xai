import json
import numpy as np
import rasterio
from rasterio.transform import from_origin
from aurora_xai.indices import normalized_difference
from aurora_xai.clustering import cluster_spectra
from aurora_xai.cli import analyze

def test_indices():
    out=normalized_difference(np.array([2.,1.,0.]),np.array([1.,1.,0.]))
    assert np.isclose(out[0],1/3) and out[1]==0 and np.isnan(out[2])

def test_cluster_repeatable():
    x=np.vstack([np.zeros((30,5)),np.ones((30,5))]).astype('float32')
    a,ia=cluster_spectra(x,2,42); b,ib=cluster_spectra(x,2,42)
    assert np.array_equal(a,b) and ia==ib

def test_report_hash_metrics_repeat(tmp_path):
    path=tmp_path/'scene.tif'; data=np.random.default_rng(9).uniform(.05,.9,(5,32,32)).astype('float32')
    with rasterio.open(path,'w',driver='GTiff',height=32,width=32,count=5,dtype='float32',crs='EPSG:32623',transform=from_origin(0,1000,10,10)) as ds: ds.write(data)
    mapping={'red':1,'green':2,'nir':3,'swir1':4,'swir2':5}
    a=analyze(path,tmp_path/'a.json',mapping,3); b=analyze(path,tmp_path/'b.json',mapping,3)
    assert a['provenance']['input_sha256']==b['provenance']['input_sha256']
    assert a['provenance']['report_content_sha256']==b['provenance']['report_content_sha256']
    assert a['processing']['indices']==b['processing']['indices']
    assert json.loads((tmp_path/'a.json').read_text())['schema_version']=='1.0.0'
