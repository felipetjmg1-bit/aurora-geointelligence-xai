"""GeoTIFF reader with metadata and explicit memory guard."""
from datetime import datetime, timezone
import rasterio

def _utc_timestamp(tags):
    raw = (tags.get("SENSING_TIME") or tags.get("DATETIME") or
           tags.get("DATE_ACQUIRED") or tags.get("TIFFTAG_DATETIME") or
           tags.get("ACQUISITION_DATETIME"))
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None

def read_scene(path, band_map, max_pixels):
    with rasterio.open(path) as ds:
        if ds.width * ds.height > max_pixels:
            raise ValueError(f"Raster excede max_pixels={max_pixels}; recorte ou reamostre.")
        if any(int(index) < 1 or int(index) > ds.count for index in band_map.values()):
            raise ValueError(f"Índices de banda devem estar entre 1 e {ds.count}.")
        selected = {}
        for name, index in band_map.items():
            values = ds.read(int(index), masked=True, out_dtype="float32")
            selected[name] = values.filled(float("nan"))
        tags = ds.tags()
        meta = {
            "width": ds.width, "height": ds.height,
            "crs": str(ds.crs) if ds.crs else None,
            "bounds": list(ds.bounds),
            "resolution": [abs(ds.transform.a), abs(ds.transform.e)],
            "transform": list(ds.transform)[:6],
            "band_indexes": {k: int(v) for k, v in band_map.items()},
            "nodata": ds.nodata, "driver": ds.driver,
            "descriptions": list(ds.descriptions),
            "acquisition_timestamp_utc": _utc_timestamp(tags),
            "source_tags": {str(k): str(v) for k, v in tags.items()},
        }
    return selected, meta
