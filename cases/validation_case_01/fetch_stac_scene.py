"""Fetch a small Sentinel-2 L2A AOI from the public Earth Search STAC API.

Uses public COG HTTP range reads; no API key. Network access is optional and
must never cause synthetic pixels to be described as satellite observations.
"""
import json
from urllib.request import Request, urlopen
import numpy as np
import rasterio
from rasterio.windows import from_bounds, Window
from rasterio.warp import transform_bounds, reproject, Resampling

STAC_SEARCH = "https://earth-search.aws.element84.com/v1/search"
# Small AOI near Brumadinho, Minas Gerais; approximate discovery extent only.
AOI_BBOX_WGS84 = [-44.20, -20.15, -44.18, -20.13]
ASSETS = {"red": "red", "green": "green", "nir": "nir", "swir1": "swir16", "swir2": "swir22"}

def find_item():
    query = {
        "collections": ["sentinel-2-l2a"],
        "bbox": AOI_BBOX_WGS84,
        "datetime": "2025-01-01T00:00:00Z/2025-12-31T23:59:59Z",
        "limit": 20,
        "query": {"eo:cloud_cover": {"lt": 40}}
    }
    request = Request(STAC_SEARCH, data=json.dumps(query).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    features = [f for f in payload.get("features", []) if all(k in f.get("assets", {}) for k in ASSETS.values())]
    if not features:
        raise RuntimeError("STAC não retornou item Sentinel-2 L2A com os cinco assets necessários.")
    return min(features, key=lambda f: float(f.get("properties", {}).get("eo:cloud_cover", 100)))

def _read_cog_window(href, bbox):
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(href) as ds:
            bounds = transform_bounds("EPSG:4326", ds.crs, *bbox, densify_pts=11)
            window = from_bounds(*bounds, transform=ds.transform).round_offsets().round_lengths()
            window = window.intersection(Window(0, 0, ds.width, ds.height))
            if window.width <= 0 or window.height <= 0:
                raise RuntimeError("AOI não intersecta o asset STAC.")
            values = ds.read(1, window=window, masked=True).filled(np.nan).astype("float32")
            return values, ds.window_transform(window), ds.crs

def fetch_scene(output_path):
    item = find_item()
    assets = item["assets"]
    red, red_transform, target_crs = _read_cog_window(assets["red"]["href"], AOI_BBOX_WGS84)
    height, width = red.shape
    stack = []
    for logical_name, asset_name in ASSETS.items():
        if logical_name == "red":
            stack.append(red)
            continue
        source, source_transform, source_crs = _read_cog_window(assets[asset_name]["href"], AOI_BBOX_WGS84)
        destination = np.full((height, width), np.nan, dtype="float32")
        reproject(source=source, destination=destination,
                  src_transform=source_transform, src_crs=source_crs,
                  dst_transform=red_transform, dst_crs=target_crs,
                  resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
        stack.append(destination)
    profile = {"driver": "GTiff", "height": height, "width": width, "count": 5,
               "dtype": "float32", "crs": target_crs, "transform": red_transform,
               "compress": "deflate", "tiled": True}
    with rasterio.open(output_path, "w", **profile) as dst:
        dst.write(np.stack(stack))
        dst.set_band_description(1, "Red B04")
        dst.set_band_description(2, "Green B03")
        dst.set_band_description(3, "NIR B08")
        dst.set_band_description(4, "SWIR1 B11")
        dst.set_band_description(5, "SWIR2 B12")
        dst.update_tags(STAC_API=STAC_SEARCH, STAC_COLLECTION=item["collection"],
                        STAC_ITEM_ID=item["id"], ACQUISITION_DATETIME=item.get("properties", {}).get("datetime", ""),
                        EO_CLOUD_COVER=str(item.get("properties", {}).get("eo:cloud_cover", "")),
                        SOURCE_STATUS="PUBLIC_SENTINEL2_L2A_COG", AOI_BBOX_WGS84=json.dumps(AOI_BBOX_WGS84),
                        REFLECTANCE_NOTE="Sentinel-2 L2A source asset values; scale metadata must be checked before physical interpretation.")
    return {"collection": item["collection"], "item_id": item["id"],
            "datetime": item.get("properties", {}).get("datetime"),
            "cloud_cover_percent": item.get("properties", {}).get("eo:cloud_cover"),
            "bbox_wgs84": AOI_BBOX_WGS84, "asset_keys": ASSETS}
