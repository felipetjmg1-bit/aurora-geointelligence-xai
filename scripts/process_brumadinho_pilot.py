#!/usr/bin/env python3
"""Download and process small-window Sentinel-2 COGs for Brumadinho (QA revision 2).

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
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_geom
from rasterio.features import geometry_mask, geometry_window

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


def score_scene_scl(scene, geometry):
    """Estimate valid SCL fraction inside the municipality before choosing a scene."""
    env = {
        "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
        "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
        "GDAL_HTTP_MULTIRANGE": "YES",
        "GDAL_HTTP_MERGE_CONSECUTIVE_RANGES": "YES",
        "GDAL_HTTP_MAX_RETRY": "3",
        "GDAL_HTTP_RETRY_DELAY": "2",
    }
    with rasterio.Env(**env):
        with rasterio.open(scene["red"]) as red_src, rasterio.open(scene["scl"]) as scl_src:
            geom_proj = transform_geom("EPSG:4674", red_src.crs, geometry, precision=6)
            window = geometry_window(red_src, [geom_proj])
            transform = red_src.window_transform(window)
            height, width = int(window.height), int(window.width)
            inside = geometry_mask([geom_proj], out_shape=(height, width), transform=transform, invert=True)
            scl = np.zeros((height, width), dtype=np.uint8)
            reproject(
                source=rasterio.band(scl_src, 1), destination=scl,
                src_transform=scl_src.transform, src_crs=scl_src.crs,
                dst_transform=transform, dst_crs=red_src.crs,
                src_nodata=scl_src.nodata if scl_src.nodata is not None else 0,
                dst_nodata=0, resampling=Resampling.nearest,
            )
            denominator = int(inside.sum())
            valid = int((inside & np.isin(scl, [4, 5])).sum())
            return valid / denominator if denominator else 0.0


def choose_pairs(items_by_year, geometry):
    scenes = {year: [scene_info(x) for x in items] for year, items in items_by_year.items()}
    pairs = []
    tiles = sorted({s["tile"] for group in scenes.values() for s in group if s["tile"]})
    for tile in tiles:
        by_year = {}
        for year in ("2024", "2025"):
            candidates = [
                s for s in scenes[year]
                if s["tile"] == tile and s["red"] and s["nir"] and s["scl"]
                and s["cloud_cover_percent"] is not None
                and 0 <= s["cloud_cover_percent"] <= MAX_CLOUD_PERCENT
            ]
            # Preflight up to the 8 lowest-cloud candidates, then choose based on
            # actual SCL-valid coverage inside the municipal polygon.
            candidates.sort(key=lambda s: (s["cloud_cover_percent"], s["datetime"] or ""))
            candidates = candidates[:8]
            for scene in candidates:
                scene["scl_valid_fraction_in_municipality"] = score_scene_scl(scene, geometry)
            by_year[year] = candidates
        before, after = by_year["2024"], by_year["2025"]
        candidates = []
        for a in before:
            for b in after:
                gap = doy_gap(a, b)
                cloud_sum = a["cloud_cover_percent"] + b["cloud_cover_percent"]
                coverage = min(a["scl_valid_fraction_in_municipality"], b["scl_valid_fraction_in_municipality"])
                candidates.append((coverage, gap, cloud_sum, a, b))
        if candidates:
            # Prefer usable spatial coverage, then seasonal proximity, then lower clouds.
            coverage, gap, cloud_sum, a, b = max(
                candidates, key=lambda x: (x[0], -x[1], -x[2])
            )
            pairs.append({
                "tile": tile, "seasonal_day_gap": gap, "cloud_sum_percent": cloud_sum,
                "minimum_scl_valid_fraction_in_municipality": coverage,
                "selection_method": "SCL preflight coverage first, seasonal day gap second, scene cloud cover third",
                "2024": a, "2025": b,
            })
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
                # Reproject the full SCL source window directly to the B04 crop grid.
                # This avoids introducing a second crop-origin mismatch at 20 m.
                scl_aligned = np.zeros(red_arr.shape[1:], dtype=np.uint8)
                reproject(
                    source=rasterio.band(scl_src, 1), destination=scl_aligned,
                    src_transform=scl_src.transform, src_crs=scl_src.crs,
                    dst_transform=red_transform, dst_crs=red_src.crs,
                    src_nodata=scl_src.nodata if scl_src.nodata is not None else 0,
                    dst_nodata=0, resampling=Resampling.nearest,
                )
            red_scale = red_src.scales[0] if red_src.scales else 1.0
            nir_scale = nir_src.scales[0] if nir_src.scales else 1.0
            red_offset = red_src.offsets[0] if red_src.offsets else 0.0
            nir_offset = nir_src.offsets[0] if nir_src.offsets else 0.0
            red = red_arr[0].astype(np.float32) * red_scale + red_offset
            nir = nir_arr[0].astype(np.float32) * nir_scale + nir_offset
            # SCL valid classes for vegetation/bare-soil NDVI screening.
            inside_municipality = geometry_mask(
                [geom_proj], out_shape=red_arr.shape[1:], transform=red_transform, invert=True
            )
            valid_scl = np.isin(scl_aligned, [4, 5])
            denominator = nir + red
            with np.errstate(divide="ignore", invalid="ignore"):
                candidate_ndvi = (nir - red) / denominator
            valid = (
                inside_municipality & (red_arr[0] != 0) & (nir_arr[0] != 0) & valid_scl
                & np.isfinite(candidate_ndvi) & (denominator > 0.02)
                & (candidate_ndvi >= -1.0) & (candidate_ndvi <= 1.0)
            )
            ndvi = np.full(red.shape, -9999.0, dtype=np.float32)
            ndvi[valid] = candidate_ndvi[valid]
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
                    scl_valid_classes="4,5",
                    processing_note="NDVI masked by SCL; municipal clip; no causal inference",
                )
            valid_count = int(valid.sum())
            total = int(inside_municipality.sum())
            crop_window_total = int(valid.size)
            vals = ndvi[valid]
            scl_counts = {str(k): int(((scl_aligned == k) & inside_municipality).sum()) for k in range(12)}
            report = {
                "scene_id": scene["id"], "datetime": scene["datetime"], "tile": tile,
                "catalog_cloud_cover_percent": scene["cloud_cover_percent"],
                "red_href": scene["red"], "nir_href": scene["nir"], "scl_href": scene["scl"],
                "crs": str(red_src.crs), "resolution_m": [abs(red_src.transform.a), abs(red_src.transform.e)],
                "shape": list(ndvi.shape), "red_scale": red_scale, "red_offset": red_offset,
                "nir_scale": nir_scale, "nir_offset": nir_offset,
                "scl_valid_classes": [4, 5], "scl_counts": scl_counts,
                "valid_pixel_count": valid_count,
                "municipal_pixel_count": total,
                "crop_window_pixel_count": crop_window_total,
                "valid_pixel_fraction_in_municipality": valid_count / total if total else 0,
                "quality_flag": "LOW_SCL_VALID_COVERAGE" if total and (valid_count / total) < 0.30 else "REVIEW_SCENE_MASK",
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


def compare_mapbiomas(downloads, geometry):
    """Reproject annual categorical WCS rasters to a common 30 m UTM grid and count transitions."""
    by_year = {x["year"]: x for x in downloads if x.get("status") == "downloaded_bbox"}
    if not all(y in by_year for y in ("2024", "2025")):
        return {"status": "not_computed", "reason": "Both MapBiomas annual GeoTIFFs were not downloaded."}
    paths = {y: Path(by_year[y]["path"]) for y in ("2024", "2025")}
    with rasterio.open(paths["2024"]) as a, rasterio.open(paths["2025"]) as b:
        if a.crs is None or b.crs is None:
            return {"status": "not_computed", "reason": "MapBiomas WCS raster has no CRS."}
        bounds = (min(a.bounds.left, b.bounds.left), min(a.bounds.bottom, b.bounds.bottom),
                  max(a.bounds.right, b.bounds.right), max(a.bounds.top, b.bounds.top))
        dst_crs = "EPSG:32723"
        dst_transform, width, height = calculate_default_transform(
            a.crs, dst_crs, a.width, a.height, *a.bounds, resolution=30
        )
        # Use the exact same target grid for both annual categorical rasters.
        arrays = {}
        for year, src in (("2024", a), ("2025", b)):
            dest = np.zeros((height, width), dtype=np.uint8)
            reproject(
                source=rasterio.band(src, 1), destination=dest,
                src_transform=src.transform, src_crs=src.crs,
                dst_transform=dst_transform, dst_crs=dst_crs,
                src_nodata=src.nodata if src.nodata is not None else 0,
                dst_nodata=0, resampling=Resampling.nearest,
            )
            arrays[year] = dest
    geom_utm = transform_geom("EPSG:4674", dst_crs, geometry, precision=6)
    inside = geometry_mask([geom_utm], out_shape=(height, width), transform=dst_transform, invert=True)
    valid = inside & (arrays["2024"] != 0) & (arrays["2025"] != 0)
    if not valid.any():
        return {"status": "not_computed", "reason": "No overlapping valid pixels inside Brumadinho."}
    before, after = arrays["2024"][valid], arrays["2025"][valid]
    pairs = np.stack((before.astype(np.uint32), after.astype(np.uint32)), axis=1)
    unique, counts = np.unique(pairs, axis=0, return_counts=True)
    transitions = []
    for (from_code, to_code), count in zip(unique.tolist(), counts.tolist()):
        transitions.append({
            "from_class": int(from_code), "to_class": int(to_code),
            "pixel_count": int(count), "area_ha_approx": float(count * 0.09),
        })
    transitions.sort(key=lambda x: x["pixel_count"], reverse=True)
    transition_csv = OUT / "mapbiomas_transitions_2024_2025.csv"
    with transition_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=["from_class", "to_class", "pixel_count", "area_ha_approx"])
        writer.writeheader()
        writer.writerows(transitions)
    special = {
        "forest_formation_3_to_mining_30": sum(x["pixel_count"] for x in transitions if x["from_class"] == 3 and x["to_class"] == 30),
        "savanna_formation_4_to_mining_30": sum(x["pixel_count"] for x in transitions if x["from_class"] == 4 and x["to_class"] == 30),
    }
    profile = {
        "driver": "GTiff", "height": height, "width": width, "count": 1,
        "dtype": "uint32", "crs": dst_crs, "transform": dst_transform,
        "nodata": 0, "compress": "deflate", "tiled": True, "BIGTIFF": "IF_SAFER",
    }
    transition_raster = OUT / "mapbiomas_transition_2024_2025_30m.tif"
    encoded = np.zeros((height, width), dtype=np.uint32)
    encoded[valid] = before.astype(np.uint32) * 1000 + after.astype(np.uint32)
    with rasterio.open(transition_raster, "w", **profile) as dst:
        dst.write(encoded, 1)
        dst.set_band_description(1, "MapBiomas 2024 class * 1000 + MapBiomas 2025 class")
    return {
        "status": "computed",
        "source_years": ["2024", "2025"],
        "source_crs": "EPSG:4674 (IDE-Sisema WCS)",
        "analysis_crs": dst_crs, "resolution_m": 30,
        "valid_municipal_pixels": int(valid.sum()),
        "area_ha_approx": float(valid.sum() * 0.09),
        "pixel_area_ha_approx": 0.09,
        "transition_count": len(transitions),
        "transitions_csv": str(transition_csv),
        "transitions_csv_sha256": sha256(transition_csv),
        "transitions": transitions,
        "priority_transitions": {
            key: {"pixels": int(value), "area_ha_approx": float(value * 0.09)}
            for key, value in special.items()
        },
        "transition_raster": str(transition_raster),
        "transition_raster_sha256": sha256(transition_raster),
        "note": "MapBiomas class transitions are thematic map differences, not field-verified change or causal evidence. Approximate 0.09 ha per 30 m pixel.",
    }


def compare_ndvi_by_mapbiomas_transition(ndvi_comparisons, mapbiomas_comparison):
    """Exploratory descriptive stratification: mean 10 m NDVI delta per 30 m MapBiomas transition."""
    transition_path = mapbiomas_comparison.get("transition_raster")
    if mapbiomas_comparison.get("status") != "computed" or not transition_path:
        return {"status": "not_computed", "reason": "MapBiomas transition raster unavailable."}
    rows = []
    per_tile = []
    with rasterio.open(transition_path) as reference:
        trans = reference.read(1)
        profile = reference.profile
        for comparison in ndvi_comparisons:
            if comparison.get("status") != "computed":
                continue
            with rasterio.open(comparison["delta_raster"]) as src:
                delta30 = np.full(trans.shape, -9999.0, dtype=np.float32)
                reproject(
                    source=rasterio.band(src, 1), destination=delta30,
                    src_transform=src.transform, src_crs=src.crs,
                    dst_transform=reference.transform, dst_crs=reference.crs,
                    src_nodata=src.nodata if src.nodata is not None else -9999,
                    dst_nodata=-9999, resampling=Resampling.average,
                )
            valid = (trans > 0) & (delta30 != -9999) & np.isfinite(delta30)
            tile_rows = []
            for code in np.unique(trans[valid]):
                mask_group = valid & (trans == code)
                vals = delta30[mask_group]
                if not vals.size:
                    continue
                from_class, to_class = int(code // 1000), int(code % 1000)
                row = {
                    "tile": comparison["tile"],
                    "from_class": from_class, "to_class": to_class,
                    "pixel_count_30m": int(vals.size),
                    "area_ha_approx": float(vals.size * 0.09),
                    "ndvi_delta_mean": float(vals.mean()),
                    "ndvi_delta_median": float(np.median(vals)),
                    "ndvi_delta_p10": float(np.percentile(vals, 10)),
                    "ndvi_delta_p90": float(np.percentile(vals, 90)),
                    "fraction_negative_ndvi_delta": float((vals < 0).mean()),
                    "fraction_positive_ndvi_delta": float((vals > 0).mean()),
                }
                rows.append(row)
                tile_rows.append(row)
            per_tile.append({
                "tile": comparison["tile"],
                "overlap_valid_30m_pixels": int(valid.sum()),
                "transition_groups": len(tile_rows),
                "statistics": tile_rows,
            })
    csv_path = OUT / "sentinel_ndvi_by_mapbiomas_transition.csv"
    if rows:
        with csv_path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    return {
        "status": "computed" if rows else "no_common_valid_pixels",
        "method": "average aggregation of 10 m Sentinel-2 NDVI delta to the 30 m MapBiomas transition grid; descriptive statistics only",
        "transition_groups_total": len(rows),
        "csv": str(csv_path) if rows else None,
        "csv_sha256": sha256(csv_path) if rows else None,
        "per_tile": per_tile,
        "warning": "Exploratory association only. No threshold was tuned, no confusion matrix or accuracy metric was calculated, and MapBiomas is not field truth.",
    }


def main():
    boundary_doc = get_json(IBGE_URL)
    geometry = geojson_geometry(boundary_doc)
    items = {year: search_scenes(geometry, interval) for year, interval in PERIODS.items()}
    pairs, scenes = choose_pairs(items, geometry)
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
    mapbiomas_comparison = compare_mapbiomas(mapbiomas.get("downloads", []), geometry)
    ndvi_mapbiomas_comparison = compare_ndvi_by_mapbiomas_transition(comparisons, mapbiomas_comparison)
    report = {
        "study_area": "Brumadinho, Minas Gerais, Brazil",
        "ibge_code": IBGE_CODE, "boundary_source": IBGE_URL,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sentinel_collection": COLLECTION, "sentinel_cloud_screen_percent": MAX_CLOUD_PERCENT,
        "sentinel_scene_reports": reports, "ndvi_comparisons": comparisons,
        "mapbiomas_wcs": mapbiomas,
        "mapbiomas_transition_analysis": mapbiomas_comparison,
        "sentinel_ndvi_by_mapbiomas_transition": ndvi_mapbiomas_comparison,
        "limitations": [
            "NDVI differences are screening signals, not proof of deforestation, degradation, mining expansion, or causality.",
            "Scene-level cloud cover is not AOI-level cloud fraction; SCL filtering is applied and its class counts are reported.",
            "MapBiomas WCS annual layers were reprojected with nearest-neighbour to a common 30 m UTM grid and compared inside the municipal polygon; class transitions remain map-to-map differences, not field truth.",
            "MapBiomas is a thematic reference product, not field truth. NDVI-by-transition statistics are exploratory only; no accuracy metric is claimed by this processing stage.",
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
