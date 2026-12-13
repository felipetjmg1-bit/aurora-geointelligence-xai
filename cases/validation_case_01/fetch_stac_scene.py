"""Discover and read a small Sentinel-2 L2A AOI from public Earth Search STAC."""
import json
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import Window, from_bounds

STAC_SEARCH = "https://earth-search.aws.element84.com/v1/search"
STAC_COLLECTION = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a"
AOI_BBOX_WGS84 = [-44.20, -20.15, -44.18, -20.13]
ASSETS = {"red": "red", "green": "green", "nir": "nir", "swir1": "swir16", "swir2": "swir22"}


def _json_request(url, payload=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/geo+json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=body, headers=headers, method="POST" if body else "GET")
    with urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def _scale_offset(asset):
    bands = asset.get("raster:bands") or [{}]
    metadata = bands[0] if bands else {}
    return float(metadata.get("scale", 1.0)), float(metadata.get("offset", 0.0))


def _read_cog_window(href, bbox, scale=1.0, offset=0.0):
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(href) as dataset:
            bounds = transform_bounds("EPSG:4326", dataset.crs, *bbox, densify_pts=11)
            window = from_bounds(*bounds, transform=dataset.transform)
            window = window.round_offsets().round_lengths()
            window = window.intersection(Window(0, 0, dataset.width, dataset.height))
            if window.width <= 0 or window.height <= 0:
                raise RuntimeError("AOI não intersecta o asset STAC.")
            masked = dataset.read(1, window=window, masked=True)
            values = masked.astype("float32").filled(np.nan)
            values = values * np.float32(scale) + np.float32(offset)
            return values, dataset.window_transform(window), dataset.crs


def find_item():
    query = {
        "collections": ["sentinel-2-l2a"],
        "bbox": AOI_BBOX_WGS84,
        "datetime": "2025-01-01T00:00:00Z/2025-12-31T23:59:59Z",
        "limit": 50,
        "query": {"eo:cloud_cover": {"lt": 40}},
    }
    payload = _json_request(STAC_SEARCH, query)
    features = [
        feature for feature in payload.get("features", [])
        if all(key in feature.get("assets", {}) for key in ASSETS.values())
    ]
    if not features:
        raise RuntimeError("STAC não retornou item Sentinel-2 L2A com os cinco assets necessários.")
    return min(features, key=lambda feature: float(
        feature.get("properties", {}).get("eo:cloud_cover", 100)
    ))


def fetch_scene(output_path):
    item = find_item()
    collection = _json_request(STAC_COLLECTION)
    assets = item["assets"]
    red_asset = assets[ASSETS["red"]]
    red_scale, red_offset = _scale_offset(red_asset)
    red, red_transform, target_crs = _read_cog_window(
        red_asset["href"], AOI_BBOX_WGS84, red_scale, red_offset
    )
    height, width = red.shape
    stack = [red]
    scales = {"red": {"scale": red_scale, "offset": red_offset}}
    for name in ("green", "nir", "swir1", "swir2"):
        asset = assets[ASSETS[name]]
        scale, offset = _scale_offset(asset)
        source, source_transform, source_crs = _read_cog_window(
            asset["href"], AOI_BBOX_WGS84, scale, offset
        )
        destination = np.full((height, width), np.nan, dtype="float32")
        reproject(
            source=source, destination=destination,
            src_transform=source_transform, src_crs=source_crs,
            dst_transform=red_transform, dst_crs=target_crs,
            resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan,
        )
        stack.append(destination)
        scales[name] = {"scale": scale, "offset": offset}

    profile = {
        "driver": "GTiff", "height": height, "width": width, "count": 5,
        "dtype": "float32", "crs": target_crs, "transform": red_transform,
        "compress": "deflate", "tiled": True,
    }
    with rasterio.open(output_path, "w", **profile) as destination:
        destination.write(np.stack(stack))
        descriptions = ("Red B04", "Green B03", "NIR B08", "SWIR1 B11", "SWIR2 B12")
        for index, description in enumerate(descriptions, start=1):
            destination.set_band_description(index, description)
        destination.update_tags(
            STAC_API=STAC_SEARCH, STAC_COLLECTION=item["collection"],
            STAC_ITEM_ID=item["id"],
            STAC_ITEM_SELF=next((link["href"] for link in item.get("links", [])
                                 if link.get("rel") == "self"), ""),
            STAC_ITEM_LICENSE=str(item.get("license", "not-declared-on-item")),
            STAC_COLLECTION_LICENSE=str(collection.get("license", "not-declared")),
            ACQUISITION_DATETIME=item.get("properties", {}).get("datetime", ""),
            EO_CLOUD_COVER=str(item.get("properties", {}).get("eo:cloud_cover", "")),
            SOURCE_STATUS="PUBLIC_SENTINEL2_L2A_COG",
            AOI_BBOX_WGS84=json.dumps(AOI_BBOX_WGS84),
            APPLIED_RASTER_SCALE_OFFSET=json.dumps(scales, sort_keys=True),
            REFLECTANCE_NOTE="STAC raster:bands scale/offset applied when supplied; missing values default to 1/0.",
        )
    selected_assets = {}
    for logical_name, asset_name in ASSETS.items():
        asset = assets[asset_name]
        selected_assets[logical_name] = {
            "asset_key": asset_name, "href": asset.get("href"),
            "type": asset.get("type"), "roles": asset.get("roles"),
            "gsd": asset.get("gsd"), "eo:bands": asset.get("eo:bands"),
            "raster:bands": asset.get("raster:bands"),
        }
    return {
        "collection": item["collection"], "item_id": item["id"],
        "item_self": next((link["href"] for link in item.get("links", [])
                           if link.get("rel") == "self"), None),
        "item_license": item.get("license"),
        "collection_license": collection.get("license"),
        "datetime": item.get("properties", {}).get("datetime"),
        "cloud_cover_percent": item.get("properties", {}).get("eo:cloud_cover"),
        "platform": item.get("properties", {}).get("platform"),
        "bbox_wgs84": AOI_BBOX_WGS84,
        "applied_scale_offset": scales, "assets": selected_assets,
    }
