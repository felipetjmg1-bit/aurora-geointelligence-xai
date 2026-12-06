#!/usr/bin/env python3
"""Download and process small-window Sentinel-2 COGs for Brumadinho.

Reads only the municipal footprint from public COGs. Attempts a small WCS
request for the official IDE-Sisema MapBiomas 2024/2025 coverages. All outputs
are evidence artifacts; no ground-truth or causal claim is made.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.warp import Resampling, reproject, transform_geom

IBGE_CODE = "3109006"
IBGE_URL = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/municipios/"
    f"{IBGE_CODE}?formato=application/vnd.geo+json&qualidade=intermediaria"
)
STAC_URL = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-c1-l2a"
GEOSERVER = "https://geoserver.meioambiente.mg.gov.br/ows"
PERIODS = {
    "2024": "2024-05-01T00:00:00Z/2024-10-31T23:59:59Z",
    "2025": "2025-05-01T00:00:00Z/2025-10-31T23:59:59Z",
}
MAX_CLOUD_PERCENT = 5.0
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/brumadinho-pilot")
OUT.mkdir(parents=True, exist_ok=True)
TIMEOUT = 120


def get_json(url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={"Accept": "application/geo+json, application/json",
                 "Content-Type": "application/json"},
        method="GET" if data is None else "POST",
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read())


def get_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Aurora-GeoIntelligence-XAI/0.1"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def geojson_geometry(doc: dict) -> dict:
    if doc.get("type") == "FeatureCollection":
        return doc["features"][0]["geometry"]
    if doc.get("type") == "Feature":
        return doc["geometry"]
    return doc


def walk_xy(coords):
    if isinstance(coords[0], (int, float)):
        yield coords[0], coords[1]
    else:
        for child in coords:
            yield from walk_xy(child)


def geom_bounds(geom):
    pts = list(walk_xy(geom["coordinates"]))
    xs, ys = zip(*pts)
    return min(xs), min(ys), max(xs), max(ys)


def search_scenes(geom, interval):
    payload = {
        "collections": [COLLECTION], "intersects": geom, "datetime": interval,
        "limit": 100, "query": {"eo:cloud_cover": {"lte": MAX_CLOUD_PERCENT}},
        "sortby": [{"field": "properties.datetime", "direction": "desc"}],
    }
    url = STAC_URL
    results = []
    for _ in range(15):
        page = get_json(url, payload)
        results.extend(page.get("features", []))
        nxt = next((x for x in page.get("links", []) if x.get("rel") == "next"), None)
        if not nxt:
            break
        url = nxt["href"]
        payload = nxt.get("body", payload) if nxt.get("method", "GET").upper() == "POST" else None
    return results


def scene_info(item):
    p, a = item.get("properties", {}), item.get("assets", {})
    item_id = item.get("id", "")
    match = re.search(r"_(T\d{2}[A-Z]{3})_", item_id)
    tile = p.get("s2:mgrs_tile") or p.get("mgrs:tile") or (match.group(1) if match else None)
    return {
        "id": item_id, "datetime": p.get("datetime"), "tile": tile,
        "cloud_cover_percent": p.get("eo:cloud_cover"),
        "red": (a.get("red") or {}).get("href"),
        "nir": (a.get("nir") or {}).get("href"),
        "scl": (a.get("scl") or {}).get("href"),
    }


def doy_gap(a, b):
    da = datetime.fromisoformat(a["datetime"].replace("Z", "+00:00"))
    db = datetime.fromisoformat(b["datetime"].replace("Z", "+00:00"))
    return abs(da.timetuple().tm_yday - db.timetuple().tm_yday)


def choose_pairs(items_by_year):
    scenes = {year: [scene_info(x) for x in items] for year, items in items_by_year.items()}
    pairs = []
    tiles = sorted({s["tile"] for group in scenes.values() for s in group if s["tile"]})
    for tile in tiles:
        before = [s for s in scenes["2024"] if s["tile"] == tile and s["red"] and s["nir"] and s["scl"]]
        after = [s for s in scenes["2025"] if s["tile"] == tile and s["red"] and s["nir"] and s["scl"]]
        candidates = [(doy_gap(a, b), a["cloud_cover_percent"] + b["cloud_cover_percent"], a, b)
                      for a in before for b in after
                      if a["cloud_cover_percent"] is not None and b["cloud_cover_percent"] is not None
                      and 0 <= a["cloud_cover_percent"] <= MAX_CLOUD_PERCENT
                      and 0 <= b["cloud_cover_percent"] <= MAX_CLOUD_PERCENT]
        if candidates:
            gap, cloud_sum, a, b = min(candidates, key=lambda x: (x[0], x[1]))
            pairs.append({"tile": tile, "seasonal_day_gap": gap, "cloud_sum_percent": cloud_sum,
                          "2024": a, "2025": b})
    return pairs, scenes


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def process_scene(scene, geometry, year, tile):
    tag = f"{year}_{tile}_{scene['id'].replace('/', '_')}"
    out_path = OUT / f"ndvi_{tag}.tif"
    env = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
        "GDAL_HTTP_MULTIRANGE": "YES",
        "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
        "GDAL_HTTP_MAX_RETRY": "3",
        "GDAL_HTTP_RETRY_DELAY": "2",
    }
    with rasterio.Env(**env):
        with rasterio.open(scene["red"]) as red_src, rasterio.open(scene["nir"]) as nir_src:
            if red_src.crs != nir_src.crs or red_src.transform != nir_src.transform or red_src.width != nir_src.width or red_src.height != nir_src.height:
                raise RuntimeError(f"B04/B08 grid mismatch in {scene['id']}")
            geom_proj = transform_geom("EPSG:4674", red_src.crs, geometry, precision=6)
            red_arr, red_transform = mask(red_src, [geom_proj], crop=True, filled=True, nodata=0)
            nir_arr, nir_transform = mask(nir_src, [geom_proj], crop=True, filled=True, nodata=0)
            if red_transform != nir_transform or red_arr.shape != nir_arr.shape:
                raise RuntimeError(f"B04/B08 crop mismatch in {scene['id']}")
            with rasterio.open(scene["scl"]) as scl_src:
                scl_proj = transform_geom("EPSG:4674", scl_src.crs, geometry, precision=6)
                scl_arr, scl_transform = mask(scl_src, [scl_proj], crop=True, filled=True, nodata=0)
                scl_aligned = np.zeros(red_arr.shape[1:], dtype=np.uint8)
                reproject(
                    source=scl_arr[0], destination=scl_aligned,
                    src_transform=scl_transform, src_crs=scl_src.crs,
                    dst_transform=red_transform, dst_crs=red_src.crs,
                    src_nodata=0, dst_nodata=0, resampling=Resampling.nearest,
                )
            red_scale = red_src.scales[0] if red_src.scales else 1.0
            nir_scale = nir_src.scales[0] if nir_src.scales else 1.0
            red_offset = red_src.offsets[0] if red_src.offsets else 0.0
            nir_offset = nir_src.offsets[0] if nir_src.offsets else 0.0
            red = red_arr[0].astype(np.float32) * red_scale + red_offset
            nir = nir_arr[0].astype(np.float32) * nir_scale + nir_offset
            # SCL valid classes for vegetation/bare-soil NDVI screening.
            valid_scl = np.isin(scl_aligned, [4, 5, 7])
            valid = (red_arr[0] != 0) & (nir_arr[0] != 0) & valid_scl & ((nir + red) != 0)
            ndvi = np.full(red.shape, -9999.0, dtype=np.float32)
            ndvi[valid] = (nir[valid] - red[valid]) / (nir[valid] + red[valid])
            profile = red_src.profile.copy()
            profile.update(driver="GTiff", height=ndvi.shape[0], width=ndvi.shape[1],
                           transform=red_transform, count=1, dtype="float32",
                           nodata=-9999.0, compress="deflate", predictor=3, tiled=True,
                           BIGTIFF="IF_SAFER")
            with rasterio.open(out_path, "w", **profile) as dst:
                dst.write(ndvi, 1)
                dst.set_band_description(1, "NDVI from Sentinel-2 B08 and B04; SCL classes 4,5,7")
                dst.update_tags(
                    scene_id=scene["id"], acquisition_datetime=scene["datetime"],
                    mgrs_tile=tile, source_collection=COLLECTION,
                    red_scale=red_scale, red_offset=red_offset,
                    nir_scale=nir_scale, nir_offset=nir_offset,
                    scl_valid_classes="4,5,7",
                    processing_note="NDVI masked by SCL; municipal clip; no causal inference",
                )
            valid_count = int(valid.sum())
            total = int(valid.size)
            vals = ndvi[valid]
            scl_counts = {str(k): int((scl_aligned == k).sum()) for k in range(12)}
            report = {
                "scene_id": scene["id"], "datetime": scene["datetime"], "tile": tile,
                "catalog_cloud_cover_percent": scene["cloud_cover_percent"],
                "red_href": scene["red"], "nir_href": scene["nir"], "scl_href": scene["scl"],
                "crs": str(red_src.crs), "resolution_m": [abs(red_src.transform.a), abs(red_src.transform.e)],
                "shape": list(ndvi.shape), "red_scale": red_scale, "red_offset": red_offset,
                "nir_scale": nir_scale, "nir_offset": nir_offset,
                "scl_valid_classes": [4, 5, 7], "scl_counts": scl_counts,
                "valid_pixel_count": valid_count, "total_crop_pixel_count": total,
                "valid_pixel_fraction": valid_count / total if total else 0,
                "ndvi_mean": float(vals.mean()) if valid_count else None,
                "ndvi_median": float(np.median(vals)) if valid_count else None,
                "ndvi_p10": float(np.percentile(vals, 10)) if valid_count else None,
                "ndvi_p90": float(np.percentile(vals, 90)) if valid_count else None,
                "output": str(out_path), "sha256": sha256(out_path),
            }
    return report


def discover_mapbiomas(geometry):
    """Try WCS GetCapabilities and small bbox GetCoverage for 2024/2025."""
    result = {"endpoint": GEOSERVER, "status": "not_attempted", "coverages": [], "downloads": []}
    try:
        caps_url = GEOSERVER + "?" + urllib.parse.urlencode({
            "service": "WCS", "version": "1.0.0", "request": "GetCapabilities"
        })
        raw = get_bytes(caps_url)
        (OUT / "idesisema-wcs-capabilities.xml").write_bytes(raw)
        root = ET.fromstring(raw)
        names = []
        for el in root.iter():
            if el.tag.split("}")[-1] in ("name", "Name") and el.text:
                value = el.text.strip()
                if "mapbiomas" in value.lower():
                    names.append(value)
        result["coverages"] = sorted(set(names))
        west, south, east, north = geom_bounds(geometry)
        midlat = (south + north) / 2
        width = max(1, math.ceil((east - west) * 111320 * math.cos(math.radians(midlat)) / 30))
        height = max(1, math.ceil((north - south) * 110540 / 30))
        for year in ("2024", "2025"):
            matches = [n for n in result["coverages"] if year in n]
            if not matches:
                continue
            coverage = matches[0]
            params = {
                "service": "WCS", "version": "1.0.0", "request": "GetCoverage",
                "coverage": coverage, "crs": "EPSG:4674", "response_crs": "EPSG:4674",
                "bbox": f"{west},{south},{east},{north}",
                "width": str(width), "height": str(height), "format": "GeoTIFF",
            }
            url = GEOSERVER + "?" + urllib.parse.urlencode(params)
            data = get_bytes(url)
            if data[:4] in (b"II*\x00", b"MM\x00*"):
                path = OUT / f"mapbiomas_mg_{year}_brumadinho.tif"
                path.write_bytes(data)
                result["downloads"].append({
                    "year": year, "coverage": coverage, "path": str(path),
                    "size_bytes": len(data), "sha256": sha256(path), "status": "downloaded_bbox",
                })
            else:
                detail = data[:1000].decode("utf-8", "replace")
                result["downloads"].append({
                    "year": year, "coverage": coverage, "status": "server_response_not_geotiff",
                    "response_preview": detail,
                })
        result["status"] = "capabilities_read"
    except Exception as exc:
        result["status"] = "unavailable"
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result


def main():
    boundary_doc = get_json(IBGE_URL)
    geometry = geojson_geometry(boundary_doc)
    items = {year: search_scenes(geometry, interval) for year, interval in PERIODS.items()}
    pairs, scenes = choose_pairs(items)
    (OUT / "sentinel2_candidates.json").write_text(json.dumps({
        "collection": COLLECTION, "max_cloud_cover_percent": MAX_CLOUD_PERCENT,
        "periods": {year: len(items[year]) for year in items},
        "pairs": pairs,
        "all_scenes": {year: scenes[year] for year in scenes},
    }, indent=2, ensure_ascii=False))
    if not pairs:
        raise RuntimeError("Nenhum par Sentinel-2 no mesmo tile passou pelo filtro de nuvens <= 5%.")

    reports = []
    for pair in pairs:
        for year in ("2024", "2025"):
            reports.append(process_scene(pair[year], geometry, year, pair["tile"]))
    comparisons = []
    by_key = {(r["tile"], r["datetime"][:4]): r for r in reports}
    for pair in pairs:
        a = by_key[(pair["tile"], "2024")]
        b = by_key[(pair["tile"], "2025")]
        with rasterio.open(a["output"]) as before, rasterio.open(b["output"]) as after:
            if before.crs != after.crs or before.transform != after.transform or before.shape != after.shape:
                comparisons.append({"tile": pair["tile"], "status": "grid_mismatch",
                                     "before_shape": before.shape, "after_shape": after.shape})
                continue
            x, y = before.read(1), after.read(1)
            valid = (x != -9999) & (y != -9999)
            delta = np.full(x.shape, -9999, dtype=np.float32)
            delta[valid] = y[valid] - x[valid]
            out = OUT / f"ndvi_delta_2025_minus_2024_{pair['tile']}.tif"
            profile = before.profile.copy()
            profile.update(dtype="float32", nodata=-9999.0, compress="deflate", predictor=3)
            with rasterio.open(out, "w", **profile) as dst:
                dst.write(delta, 1)
                dst.set_band_description(1, "NDVI 2025 minus NDVI 2024")
            vals = delta[valid]
            comparisons.append({
                "tile": pair["tile"], "status": "computed",
                "valid_common_pixels": int(valid.sum()),
                "delta_mean": float(vals.mean()) if valid.any() else None,
                "delta_median": float(np.median(vals)) if valid.any() else None,
                "delta_p10": float(np.percentile(vals, 10)) if valid.any() else None,
                "delta_p90": float(np.percentile(vals, 90)) if valid.any() else None,
                "delta_raster": str(out), "delta_sha256": sha256(out),
            })

    mapbiomas = discover_mapbiomas(geometry)
    report = {
        "study_area": "Brumadinho, Minas Gerais, Brazil",
        "ibge_code": IBGE_CODE, "boundary_source": IBGE_URL,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sentinel_collection": COLLECTION, "sentinel_cloud_screen_percent": MAX_CLOUD_PERCENT,
        "sentinel_scene_reports": reports, "ndvi_comparisons": comparisons,
        "mapbiomas_wcs": mapbiomas,
        "limitations": [
            "NDVI differences are screening signals, not proof of deforestation, degradation, mining expansion, or causality.",
            "Scene-level cloud cover is not AOI-level cloud fraction; SCL filtering is applied and its class counts are reported.",
            "MapBiomas WCS retrieval is attempted but must be checked for successful coverage download and correct CRS/grid.",
            "MapBiomas is a thematic reference product, not field truth. No accuracy metric is claimed by this processing stage.",
            "The municipal boundary is a large AOI; each COG is read by the geometry window rather than downloaded as a complete tile.",
        ],
    }
    (OUT / "processing_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    with (OUT / "scene_metrics.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(reports[0].keys()))
        writer.writeheader()
        for row in reports:
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in row.items()})
    print(json.dumps({
        "scene_reports": len(reports), "comparisons": comparisons,
        "mapbiomas_status": mapbiomas["status"],
        "mapbiomas_coverages": mapbiomas["coverages"],
        "mapbiomas_downloads": mapbiomas["downloads"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
