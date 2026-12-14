"""Deterministic spectral clustering with descriptive band contribution."""
import numpy as np
from sklearn.cluster import MiniBatchKMeans
def cluster_spectra(matrix,clusters=5,random_state=42):
    x=np.asarray(matrix,dtype=np.float32)
    if x.ndim!=2 or x.shape[0]<clusters or x.shape[1]<1: raise ValueError("Matriz espectral inválida.")
    valid=np.isfinite(x).all(axis=1)
    if valid.sum()<clusters: raise ValueError("Pixels válidos insuficientes para clusterização.")
    means=x[valid].mean(axis=0); std=x[valid].std(axis=0)
    z=(x[valid]-means)/np.maximum(std,1e-6)
    model=MiniBatchKMeans(n_clusters=clusters,random_state=random_state,n_init=3,batch_size=min(2048,max(256,clusters*32)),max_iter=100,reassignment_ratio=0.0)
    labels=np.full(x.shape[0],-1,dtype=np.int16); labels[valid]=model.fit_predict(z)
    importance=np.mean(np.abs(model.cluster_centers_),axis=0); total=float(importance.sum())
    shares=(importance/total*100).tolist() if total else [100.0/x.shape[1]]*x.shape[1]
    return labels,{"algorithm":"scikit-learn MiniBatchKMeans","random_state":random_state,"valid_pixels":int(valid.sum()),"band_contribution_percent":[round(float(v),6) for v in shares]}
