#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds
from rasterio.windows import Window, from_bounds, transform as window_transform

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aurora_geointelligence.data_catalog import search_sentinel2_l2a
from aurora_geointelligence.sentinel2_ingest import build_sentinel2_stack
from aurora_geointelligence.services import analyze_upload

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts/demo-sentinel2")
OUT.mkdir(parents=True, exist_ok=True)

BBOX = tuple(float(x) for x in os.getenv(
    "AURORA_KIT_BBOX", "-44.12,-20.30,-44.08,-20.26"
).split(","))
DATE_RANGE = ("2025-06-01", "2025-08-31")
MAX_CLOUD = 20.0
CROP_M = 3000.0


def _env():
    return rasterio.Env(AWS_NO_SIGN_REQUEST="YES", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
                        GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="2")


def save_window(src_href: str, window: Window, grid, out: Path,
                resampling: Resampling = Resampling.bilinear) -> None:
    """Read `window` in `grid` (crs, transform, width, height); reprojects if needed."""
    crs, transform, width, height = grid
    with _env():
        with rasterio.open(src_href) as src:
            if src.crs == crs and src.transform.almost_equals(transform) and src.width == width:
                reader = src
            else:
                reader = WarpedVRT(src, crs=crs, transform=transform, width=width,
                                   height=height, resampling=resampling,
                                   dtype="float32")
            try:
                data = reader.read(1, window=window, masked=True, out_dtype="float32")
            finally:
                if reader is not src:
                    reader.close()
    meta = {"driver": "GTiff", "height": data.shape[0], "width": data.shape[1],
            "count": 1, "dtype": "float32", "nodata": np.nan, "compress": "deflate",
            "crs": crs, "transform": window_transform(window, transform)}
    with rasterio.open(out, "w", **meta) as dst:
        dst.write(data.filled(np.nan).astype(np.float32), 1)


def main() -> None:
    print("[1/5] Searching STAC for Sentinel-2 L2A (low cloud, AOI Brumadinho)...")
    catalog = search_sentinel2_l2a(BBOX, *DATE_RANGE, max_cloud_cover=MAX_CLOUD, limit=5)
    scene = min((s for s in catalog["scenes"] if s["cloud_cover_percent"] is not None),
                key=lambda s: s["cloud_cover_percent"], default=None)
    if scene is None:
        raise SystemExit("No scenes found in the AOI/date range.")
    assets = scene["assets"]

    def href(key):
        asset = assets.get(key) or assets.get(key.upper()) or {}
        return asset.get("href")

    red_h, nir_h, scl_h = href("red"), href("nir"), href("scl")
    if not all((red_h, nir_h, scl_h)):
        raise SystemExit(f"Missing assets: {scene['asset_keys_available']}")
    print(f"    scene={scene['id']} cloud={scene['cloud_cover_percent']}% mgrs={scene['mgrs_tile']}")

    print("[2/5] Windowed crop B04/B08/SCL (~3 km window)...")
    with _env(), rasterio.open(red_h) as red:
        bounds_ds = transform_bounds("EPSG:4326", red.crs, *BBOX)
        cx, cy = sum(bounds_ds[::2]) / 2, sum(bounds_ds[1::2]) / 2
        half = CROP_M / 2
        win = from_bounds(cx - half, cy - half, cx + half, cy + half, transform=red.transform)
        window = Window(max(0, int(win.col_off)), max(0, int(win.row_off)),
                        int(win.width), int(win.height))
        grid = (red.crs, red.transform, red.width, red.height)
        win_w, win_h = int(window.width), int(window.height)
    for name, h in (("b04", red_h), ("b08", nir_h), ("scl", scl_h)):
        resampling = Resampling.nearest if name == "scl" else Resampling.bilinear
        save_window(h, window, grid, OUT / f"{name}.tif", resampling=resampling)
    print(f"    crops: {win_w}x{win_h} px in {grid[0]}")

    print("[3/5] Building co-registered stack...")
    stack_report = build_sentinel2_stack(str(OUT / "b04.tif"), str(OUT / "b08.tif"),
                                         str(OUT / "scl.tif"), OUT / "s2_stack.tif")
    print(f"    stack: {stack_report['width']}x{stack_report['height']}, sha256={stack_report['stack_sha256'][:16]}...")

    print("[4/5] Running Aurora analysis (NDVI = NIR - Red / NIR + Red)...")
    original, overlay, index_img, archive, report_json = analyze_upload(
        OUT / "s2_stack.tif", n_clusters=5, index_type="NDVI", band_a=2, band_b=1
    )
    report = json.loads(report_json)
    ndvi = report.get("spectral_index") or {}
    print(f"    NDVI min/max/mean: {ndvi.get('min')} / {ndvi.get('max')} / {ndvi.get('mean')}"
          f" | valid px: {ndvi.get('valid_pixel_fraction')}")

    print("[5/5] Writing evidence...")
    (OUT / "analysis_report.json").write_text(report_json, encoding="utf-8")
    evidence = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": {"catalog": catalog["catalog"], "collection": catalog["collection"],
                   "scene_id": scene["id"], "cloud_cover_percent": scene["cloud_cover_percent"],
                   "datetime": scene["datetime"], "mgrs_tile": scene["mgrs_tile"]},
        "aoi_bbox_wgs84": BBOX,
        "window_px": [win_w, win_h],
        "stack_sha256": stack_report["stack_sha256"],
        "archive": str(archive),
        "claims": "Descriptive statistics and exploratory index only; no land-cover or causal claim.",
    }
    (OUT / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"    artifacts: {OUT}")
    print(json.dumps({"ndvi": ndvi, "archive": str(archive)}, indent=2))


if __name__ == "__main__":
    main()
