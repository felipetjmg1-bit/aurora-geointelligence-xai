"""Human-readable statistics derived from observed pixels and assignments."""
import numpy as np
def explain_classes(labels,indices,feature_names,band_contribution):
    result={}; labels=np.asarray(labels)
    for class_id in sorted(int(v) for v in np.unique(labels) if v>=0):
        mask=labels==class_id; stats={}
        for name,array in indices.items():
            values=np.asarray(array).reshape(-1)[mask]; values=values[np.isfinite(values)]
            stats[name]={"mean":float(values.mean()) if values.size else None,"std":float(values.std()) if values.size else None,"n":int(values.size)}
        result[str(class_id)]={"pixel_count":int(mask.sum()),"indices":stats,"band_contribution_percent":dict(zip(feature_names,band_contribution)),"human_rule":"Cluster espectral não supervisionado; consulte as estatísticas dos índices. O ID não representa classe temática validada."}
    return result
