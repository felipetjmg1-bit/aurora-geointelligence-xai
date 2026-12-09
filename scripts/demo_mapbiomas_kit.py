#!/usr/bin/env python3
from __future__ import annotations

import json
import hashlib
import os
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from aurora_geointelligence.data_catalog import search_sentinel2_l2a
from aurora_geointelligence.sentinel2_ingest import build_sentinel2_stack

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_sentinel2_real import BBOX, CROP_M, _env, save_window  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else str(Path.home() / "Downloads"))
WORK = Path(os.getenv("AURORA_KIT_WORK_DIR", "artifacts/mapbiomas-kit"))
GEOSERVER = "https://geoserver.meioambiente.mg.gov.br/ows"
NDVI_DECLINE_THRESHOLD = -0.15


def fetch_scene(date_range: tuple[str, str], max_cloud: float = 10.0) -> dict:
    catalog = search_sentinel2_l2a(BBOX, *date_range, max_cloud_cover=max_cloud, limit=5)
    scene = min((s for s in catalog["scenes"] if s["cloud_cover_percent"] is not None),
                key=lambda s: s["cloud_cover_percent"], default=None)
    if scene is None:
        raise SystemExit(f"No Sentinel-2 scene for {date_range}")
    return scene


def scene_hrefs(scene: dict) -> dict[str, str]:
    assets = scene["assets"]
    out = {}
    for key in ("red", "nir", "scl"):
        asset = assets.get(key) or assets.get(key.upper()) or {}
        if not asset.get("href"):
            raise SystemExit(f"Scene {scene['id']} missing asset {key}")
        out[key] = asset["href"]
    return out


def crop_scene(scene: dict, tag: str) -> tuple[Path, tuple, Window]:
    hrefs = scene_hrefs(scene)
    with _env(), rasterio.open(hrefs["red"]) as red:
        bounds_ds = transform_bounds("EPSG:4326", red.crs, *BBOX)
        cx, cy = sum(bounds_ds[::2]) / 2, sum(bounds_ds[1::2]) / 2
        half = CROP_M / 2
        win = from_bounds(cx - half, cy - half, cx + half, cy + half, transform=red.transform)
        window = Window(max(0, int(win.col_off)), max(0, int(win.row_off)),
                        int(win.width), int(win.height))
        grid = (red.crs, red.transform, red.width, red.height)
    for name in ("b04", "b08", "scl"):
        resampling = Resampling.nearest if name == "scl" else Resampling.bilinear
        save_window(hrefs[{"b04": "red", "b08": "nir", "scl": "scl"}[name]], window, grid,
                    WORK / f"{tag}_{name}.tif", resampling=resampling)
    stack = WORK / f"s2_stack_{tag}.tif"
    build_sentinel2_stack(str(WORK / f"{tag}_b04.tif"), str(WORK / f"{tag}_b08.tif"),
                          str(WORK / f"{tag}_scl.tif"), stack)
    return stack, grid, window


def ndvi(stack_path: Path) -> tuple[np.ndarray, dict]:
    with rasterio.open(stack_path) as ds:
        red, nir = ds.read(1).astype("float64"), ds.read(2).astype("float64")
        profile = ds.profile
    denom = nir + red
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi_arr = np.where(denom > 0, (nir - red) / denom, np.nan)
    return ndvi_arr, profile


def write_scaled_b04(src_tif: Path, dst: Path, scale: float = 0.0001) -> None:
    with rasterio.open(src_tif) as ds:
        data = ds.read(1).astype("float32") * scale
        profile = ds.profile.copy()
    profile.update(dtype="float32", nodata=np.nan, compress="deflate")
    with rasterio.open(dst, "w", **profile) as dst_ds:
        dst_ds.write(np.where(np.isfinite(data), data, np.nan), 1)


def fetch_mapbiomas(year: int, out: Path) -> None:
    west, south, east, north = BBOX
    midlat = (south + north) / 2
    width = max(1, int(np.ceil((east - west) * 111320 * np.cos(np.radians(midlat)) / 30)))
    height = max(1, int(np.ceil((north - south) * 110540 / 30)))
    params = {
        "service": "WCS", "version": "1.0.0", "request": "GetCoverage",
        "coverage": f"IDE:ide_1402_mg_uso_terra_mapbiomas_{year}",
        "crs": "EPSG:4326", "response_crs": "EPSG:4326",
        "bbox": f"{west},{south},{east},{north}",
        "width": str(width), "height": str(height), "format": "GeoTIFF",
    }
    url = GEOSERVER + "?" + urllib.parse.urlencode(params)
    data = urllib.request.urlopen(url, timeout=120).read()
    if data[:4] not in (b"II*\x00", b"MM\x00*"):
        raise SystemExit(f"MapBiomas {year}: server did not return GeoTIFF: {data[:200]!r}")
    out.write_bytes(data)


def _stac_item_href(scene_id: str, key: str) -> str:
    url = ("https://earth-search.aws.element84.com/v1/collections/"
           f"sentinel-2-c1-l2a/items/{scene_id}")
    item = json.loads(urllib.request.urlopen(url, timeout=60).read())
    asset = item["assets"].get(key) or {}
    if not asset.get("href"):
        raise SystemExit(f"Scene {scene_id} missing asset {key}")
    return asset["href"]


def render_truecolor(scene: dict, window: Window, grid: tuple, out: Path) -> None:
    import matplotlib.image
    for band, key in (("b04", "red"), ("b03", "green"), ("b02", "blue")):
        save_window(_stac_item_href(scene["id"], key), window, grid,
                    WORK / f"tc_{band}.tif")
    bands = []
    for band in ("b04", "b03", "b02"):
        with rasterio.open(WORK / f"tc_{band}.tif") as ds:
            bands.append(ds.read(1))
    rgb = np.stack(bands, axis=-1)
    lo, hi = np.nanpercentile(rgb[np.isfinite(rgb)], (2, 98))
    rgb = np.clip((rgb - lo) / max(hi - lo, 1e-6), 0, 1)
    rgb = np.where(np.isfinite(rgb), rgb, 0)
    matplotlib.image.imsave(str(out), rgb.astype("float32"))


def build_mask(stack_before: Path, stack_after: Path, ref_path: Path, out: Path) -> dict:
    ndvi_before, _ = ndvi(stack_before)
    ndvi_after, src_profile = ndvi(stack_after)
    delta = ndvi_after - ndvi_before
    with rasterio.open(ref_path) as ref:
        dst_profile = ref.profile.copy()
        dst_shape = (ref.height, ref.width)
        dst_crs, dst_transform = ref.crs, ref.transform
    delta_dst = np.full(dst_shape, np.nan, dtype="float32")
    reproject(delta.astype("float32"), delta_dst,
              src_transform=src_profile["transform"], src_crs=src_profile["crs"],
              dst_transform=dst_transform, dst_crs=dst_crs,
              resampling=Resampling.bilinear)
    valid = np.isfinite(delta_dst)
    predicted = np.where(valid & (delta_dst <= NDVI_DECLINE_THRESHOLD), 1, 0).astype("uint8")
    predicted[~valid] = 255
    dst_profile.update(count=1, dtype="uint8", nodata=255, compress="deflate")
    with rasterio.open(out, "w", **dst_profile) as dst:
        dst.write(predicted, 1)
    return {"predicted_change_px": int((predicted == 1).sum()),
            "invalid_px": int((predicted == 255).sum()),
            "ndvi_decline_threshold": NDVI_DECLINE_THRESHOLD}


def main() -> None:
    if OUT.exists() and any(OUT.iterdir()):
        raise SystemExit(f"Output directory is not empty: {OUT}")
    WORK.mkdir(parents=True, exist_ok=True)
    print(f"[1/6] Sentinel-2 scene BEFORE (Mar/2025)... AOI={BBOX}")
    s_before = fetch_scene(("2025-03-01", "2025-03-31"), max_cloud=10.0)
    print(f"    {s_before['id']} cloud={s_before['cloud_cover_percent']}%")
    stack_before, _, _ = crop_scene(s_before, "antes")

    print("[2/6] Sentinel-2 scene AFTER (Aug/2025)...")
    s_after = fetch_scene(("2025-06-01", "2025-08-31"), max_cloud=20.0)
    print(f"    {s_after['id']} cloud={s_after['cloud_cover_percent']}%")
    stack_after, grid_after, window_after = crop_scene(s_after, "depois")

    print("[3/6] MapBiomas WCS 2024/2025 (IDE-Sisema/MG)...")
    mb24, mb25 = WORK / "mb_2024.tif", WORK / "mb_2025.tif"
    fetch_mapbiomas(2024, mb24)
    fetch_mapbiomas(2025, mb25)

    print("[4/6] Predicted mask = NDVI decline (Aug-Mar) on MapBiomas grid...")
    mask_info = build_mask(stack_before, stack_after, mb24, WORK / "predicted_mask.tif")
    print(f"    {mask_info}")

    print("[5/6] Copying numbered files to output directory...")
    OUT.mkdir(parents=True, exist_ok=True)
    render_truecolor(s_after, window_after, grid_after, OUT / "1_cena_qualquer.png")
    shutil.copy2(WORK / "depois_b04.tif", OUT / "2_inspecao.tif")
    write_scaled_b04(WORK / "antes_b04.tif", OUT / "3_cena_antes.tif")
    write_scaled_b04(WORK / "depois_b04.tif", OUT / "4_cena_depois.tif")
    shutil.copy2(stack_before, OUT / "5_s2_antes.tif")
    shutil.copy2(stack_after, OUT / "6_s2_depois.tif")
    shutil.copy2(WORK / "predicted_mask.tif", OUT / "7_mascara_prevista.tif")
    shutil.copy2(mb24, OUT / "8_mapa_2024.tif")
    shutil.copy2(mb25, OUT / "9_mapa_2025.tif")
    readme = f"""KIT DE TESTE — DADOS REAIS PÚBLICOS (AOI {BBOX})
=================================================
Sentinel-2 L2A (Element84 Earth Search, sem custo) + MapBiomas (IDE-Sisema/MG, WCS público).
OBS: a camada MapBiomas via WCS só cobre Minas Gerais — AOIs fora de MG não têm referência.

ORDEM DE UPLOAD (de cima para baixo na página):

1) Análise principal
   Imagem de entrada ..........> 1_cena_qualquer.png

2) Inspeção de qualidade
   GeoTIFF ....................> 2_inspecao.tif

3) Comparação de cenas
   Cena anterior ..............> 3_cena_antes.tif   (Sentinel-2, {s_before['datetime'][:10]})
   Cena posterior .............> 4_cena_depois.tif  (Sentinel-2, {s_after['datetime'][:10]})
   Limiar .....................> 0.05

4) Monitoramento NDVI Sentinel-2
   Cena anterior empilhada ....> 5_s2_antes.tif   (stack B04/B08/SCL)
   Cena posterior empilhada ...> 6_s2_depois.tif
   Bandas: vermelha=1, NIR=2, SCL=3 | Limiar queda NDVI=0.2

5) Validação MapBiomas
   Máscara prevista ...........> 7_mascara_prevista.tif
   MapBiomas ano inicial ......> 8_mapa_2024.tif
   MapBiomas ano final ........> 9_mapa_2025.tif
   Códigos florestais .........> 3   (classe 3 = Floresta)

Cenas: {s_before['id']} (cloud {s_before['cloud_cover_percent']}%), {s_after['id']} (cloud {s_after['cloud_cover_percent']}%)
"""
    (OUT / "LEIA-ME_TESTE.txt").write_text(readme, encoding="utf-8")

    print("[6/6] Smoke test: evaluate_change_against_reference...")
    from aurora_geointelligence.environmental_validation import evaluate_change_against_reference
    result = evaluate_change_against_reference(
        OUT / "7_mascara_prevista.tif", OUT / "8_mapa_2024.tif", OUT / "9_mapa_2025.tif",
        forest_class_codes=(3,))
    (WORK / "evaluation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    files = sorted([*OUT.glob("[1-9]_*.tif"), *OUT.glob("[1-9]_*.png")])
    provenance = {
        "bbox_wgs84": BBOX,
        "sources": {
            "sentinel2": "https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a",
            "mapbiomas_wcs": GEOSERVER,
        },
        "scenes": [
            {"id": scene["id"], "date": scene["datetime"], "cloud_percent": scene["cloud_cover_percent"]}
            for scene in (s_before, s_after)
        ],
        "mapbiomas_years": [2024, 2025],
        "prediction": mask_info,
        "evaluation": {
            "confusion_matrix": result["confusion_matrix"],
            "metrics": result["metrics"],
            "limitations": result["limitations"],
        },
        "files_sha256": {
            file.name: hashlib.sha256(file.read_bytes()).hexdigest()
            for file in sorted(files)
        },
    }
    (OUT / "PROVENIENCIA.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2)[:2000])
    print(f"\nKit real em {OUT} — arquivos 1..9 + LEIA-ME_TESTE.txt + PROVENIENCIA.json")


if __name__ == "__main__":
    main()
