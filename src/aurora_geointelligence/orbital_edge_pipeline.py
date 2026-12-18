"""Aurora Orbital X-37: lightweight, auditable edge inference for geospatial rasters.

This module performs scene-quality triage and scene-relative spectral anomaly screening.
It does NOT identify physical causes (fire, deforestation, thermal hotspots) or claim
orbital qualification. Rasterio is required for GeoTIFF; NumPy is required throughout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

VERSION = "0.1.0"
DEFAULT_CLOUD_THRESHOLD = 0.35


def _canonical_bytes(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _synthetic_scene(seed: int = 37, shape: tuple[int, int] = (256, 256)) -> tuple[np.ndarray, dict[str, Any], str]:
    if len(shape) != 2 or min(shape) < 8:
        raise ValueError("Synthetic scene dimensions must be >= 8 pixels.")
    rng = np.random.default_rng(seed)
    h, w = shape
    data = rng.normal(0.32, 0.045, (h, w, 5)).astype(np.float32)
    # Synthetic bright, low-saturation patch for cloud-triage regression tests.
    data[8:h // 3, w // 2: min(w, w // 2 + w // 3), :3] = 0.91
    # Spectral deviation patch, intentionally not assigned a physical cause.
    data[h // 2:min(h, h // 2 + h // 5), w // 8:min(w, w // 8 + w // 5), 2] += 0.28
    data = np.clip(data, 0.0, 1.0)
    meta = {"source_type": "synthetic_fallback", "seed": seed, "shape_hwc": list(data.shape),
            "band_names": ["red", "green", "blue", "nir", "swir1"]}
    source_hash = _sha256_bytes(_canonical_bytes({"metadata": meta, "array_sha256": _sha256_bytes(data.tobytes())}))
    return data, meta, source_hash


def _load_scene(input_path: str | Path | None, seed: int = 37,
                band_indexes: tuple[int, ...] | None = None) -> tuple[np.ndarray, dict[str, Any], str]:
    if input_path is None:
        return _synthetic_scene(seed)
    path = Path(input_path).expanduser().resolve()
    if not path.is_file() or path.is_symlink():
        raise FileNotFoundError(f"Input must be an existing regular file: {path}")
    source_hash = sha256_file(path)
    if path.suffix.lower() == ".npy":
        arr = np.load(path, allow_pickle=False)
        if arr.ndim == 2:
            arr = arr[..., None]
        if arr.ndim != 3:
            raise ValueError("NPY input must be HxW or HxWxBands.")
        if arr.shape[0] < 8 or arr.shape[1] < 8:
            raise ValueError("Raster dimensions must be at least 8x8.")
        if band_indexes:
            if min(band_indexes) < 1 or max(band_indexes) > arr.shape[-1]:
                raise ValueError("Band indexes are 1-based and must exist in the NPY array.")
            arr = arr[..., [i - 1 for i in band_indexes]]
        meta = {"source_type": "npy", "source_name": path.name, "shape_hwc": list(arr.shape)}
        return _normalize(arr), meta, source_hash

    try:
        import rasterio
    except ImportError as exc:
        raise RuntimeError("GeoTIFF support requires rasterio: pip install rasterio") from exc
    with rasterio.open(path) as ds:
        if ds.width < 8 or ds.height < 8:
            raise ValueError("Raster dimensions must be at least 8x8.")
        indexes = band_indexes or tuple(range(1, min(ds.count, 5) + 1))
        if not indexes or min(indexes) < 1 or max(indexes) > ds.count:
            raise ValueError(f"Invalid 1-based band indexes for {ds.count} available bands.")
        arr = np.moveaxis(ds.read(indexes, masked=True).filled(np.nan), 0, -1)
        meta = {"source_type": "geotiff", "source_name": path.name, "crs": str(ds.crs) if ds.crs else None,
                "transform": list(ds.transform)[:6], "width": ds.width, "height": ds.height,
                "band_count": ds.count, "selected_band_indexes_1based": list(indexes),
                "descriptions": [ds.descriptions[i - 1] for i in indexes], "nodata": ds.nodata}
    return _normalize(arr), meta, source_hash


def _normalize(array: np.ndarray) -> np.ndarray:
    arr = np.asarray(array, dtype=np.float32)
    finite = np.isfinite(arr)
    if not finite.any():
        raise ValueError("Input contains no finite samples.")
    # Satellite reflectance commonly arrives as integer DN or scaled 0..10000.
    p99 = float(np.nanpercentile(arr[finite], 99.9))
    if p99 > 1.5:
        divisor = 10000.0 if p99 <= 20000 else p99
        arr = arr / divisor
    arr = np.where(np.isfinite(arr), arr, np.nan)
    return np.clip(arr, 0.0, 1.0)


def cloud_triage(array: np.ndarray, threshold: float = DEFAULT_CLOUD_THRESHOLD) -> dict[str, Any]:
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("cloud threshold must be in [0, 1].")
    visible = array[..., :min(3, array.shape[-1])]
    brightness = visible.mean(axis=-1)
    saturation = visible.max(axis=-1) - visible.min(axis=-1)
    valid = np.isfinite(visible).all(axis=-1)
    cloud_like = (brightness >= 0.72) & (saturation <= 0.20) & valid
    valid_fraction = float(valid.mean())
    fraction = float(cloud_like.sum() / max(int(valid.sum()), 1))
    return {"cloud_like_fraction": round(fraction, 7), "cloud_discard_threshold": threshold,
            "discard_scene": bool(fraction >= threshold or valid_fraction < 0.5),
            "valid_pixel_fraction": round(valid_fraction, 7),
            "method": "visible_brightness_low_saturation_heuristic",
            "limitation": "not a sensor-calibrated or validated cloud mask"}


def spectral_anomaly(array: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    flat = array.reshape(-1, array.shape[-1]).astype(np.float32, copy=False)
    usable_bands = np.isfinite(flat).any(axis=0)
    flat = flat[:, usable_bands]
    if flat.shape[1] == 0:
        raise ValueError("No valid spectral samples are available.")
    median = np.nanmedian(flat, axis=0)
    mad = np.nanmedian(np.abs(flat - median), axis=0)
    robust_scale = np.maximum(1.4826 * mad, 1e-3)
    z = np.abs((flat - median) / robust_scale)
    squared = np.minimum(z, 12.0) ** 2
    counts = np.isfinite(squared).sum(axis=1)
    raw = np.sqrt(np.nansum(squared, axis=1) / np.maximum(counts, 1))
    raw[counts == 0] = np.nan
    scores = np.clip(raw / 8.0, 0.0, 1.0).reshape(array.shape[:2]).astype(np.float32)
    valid_scores = scores[np.isfinite(scores)]
    if valid_scores.size == 0:
        raise ValueError("No valid pixels are available for anomaly scoring.")
    threshold = float(np.quantile(valid_scores, 0.97))
    mask = np.isfinite(scores) & (scores >= threshold)
    valid_count = max(int(np.isfinite(scores).sum()), 1)
    return scores, {"method": "per_band_median_mad_spectral_deviation", "threshold": round(threshold, 7),
                    "candidate_fraction": round(float(mask.sum() / valid_count), 7), "candidate_pixels": int(mask.sum()),
                    "valid_scored_pixels": int(valid_count), "bands_used": int(usable_bands.sum()),
                    "interpretation": "scene-relative spectral deviation; no physical cause inferred"}


def _write_pgm(path: Path, array: np.ndarray) -> None:
    values = np.rint(np.clip(np.nan_to_num(array, nan=0.0), 0, 1) * 255).astype(np.uint8)
    with path.open("wb") as stream:
        stream.write(f"P5\n{values.shape[1]} {values.shape[0]}\n255\n".encode("ascii"))
        stream.write(values.tobytes())


def _write_ppm(path: Path, array: np.ndarray) -> None:
    heat = np.clip(np.nan_to_num(array, nan=0.0), 0, 1)[..., None]
    rgb = np.zeros((*array.shape, 3), dtype=np.float32)
    rgb[..., 0] = 255.0 * heat[..., 0]
    rgb[..., 1] = 64.0 * heat[..., 0]
    rgb[..., 2] = 8.0 * heat[..., 0]
    with path.open("wb") as stream:
        stream.write(f"P6\n{array.shape[1]} {array.shape[0]}\n255\n".encode("ascii"))
        stream.write(np.rint(rgb).astype(np.uint8).tobytes())


def run_pipeline(input_path: str | Path | None = None, output_dir: str | Path = "outputs",
                 cloud_threshold: float = DEFAULT_CLOUD_THRESHOLD, seed: int = 37,
                 band_indexes: tuple[int, ...] | None = None) -> dict[str, Any]:
    if not 0.0 <= cloud_threshold <= 1.0:
        raise ValueError("cloud_threshold must be in [0, 1].")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    timings: dict[str, float] = {}
    start = time.perf_counter()
    t = time.perf_counter()
    scene, source_meta, source_hash = _load_scene(input_path, seed, band_indexes)
    timings["load_ms"] = (time.perf_counter() - t) * 1000
    t = time.perf_counter()
    quality = cloud_triage(scene, cloud_threshold)
    timings["cloud_triage_ms"] = (time.perf_counter() - t) * 1000
    t = time.perf_counter()
    heat, anomaly = spectral_anomaly(scene)
    timings["anomaly_ms"] = (time.perf_counter() - t) * 1000
    t = time.perf_counter()
    heatmap_path, overlay_path = output / "xai_heatmap.pgm", output / "xai_overlay.ppm"
    _write_pgm(heatmap_path, heat)
    _write_ppm(overlay_path, heat)
    timings["xai_export_ms"] = (time.perf_counter() - t) * 1000
    timings["total_ms"] = (time.perf_counter() - start) * 1000

    payload: dict[str, Any] = {
        "schema_version": "aurora-orbital-alert/v1",
        "pipeline": "Aurora GeoIntelligence XAI / Aurora Orbital X-37",
        "pipeline_version": VERSION,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "discard_cloud" if quality["discard_scene"] else "processed",
        "source": {**source_meta, "sha256": source_hash},
        "quality": quality,
        "anomaly": anomaly,
        "explainability": {
            "heatmap_file": heatmap_path.name, "overlay_file": overlay_path.name,
            "method": "normalized spectral deviation intensity",
            "causal_summary": "Highlighted pixels deviate from the scene's robust per-band baseline. "
                              "The map explains the numerical anomaly score, not its physical cause."
        },
        "assessment": {
            "alerts": (["spectral_anomaly_candidate"] if anomaly["candidate_pixels"] else [])
                      + (["scene_cloud_contaminated"] if quality["discard_scene"] else []),
            "confidence_score_heuristic": round(float(np.quantile(heat, 0.99)), 7),
            "confidence_semantics": "uncalibrated heuristic score, not probability",
            "downstream_recommended": not quality["discard_scene"]
        },
        "runtime": {"stage_timings_ms": {k: round(v, 3) for k, v in timings.items()}},
        "integrity": {"source_sha256": source_hash, "payload_sha256": None}
    }
    payload["integrity"]["payload_sha256"] = _sha256_bytes(_canonical_bytes(payload))
    package_path = output / "alert_package.json"
    package_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                            encoding="utf-8")
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="GeoTIFF or NPY. Omit for deterministic synthetic fallback.")
    parser.add_argument("--output", default="outputs/orbital_edge")
    parser.add_argument("--cloud-threshold", type=float, default=DEFAULT_CLOUD_THRESHOLD)
    parser.add_argument("--seed", type=int, default=37)
    parser.add_argument("--bands", help="Optional 1-based comma-separated GeoTIFF/NPY band indexes.")
    args = parser.parse_args(argv)
    indexes = tuple(int(x) for x in args.bands.split(",")) if args.bands else None
    result = run_pipeline(args.input, args.output, args.cloud_threshold, args.seed, indexes)
    print(json.dumps({"status": result["status"], "alerts": result["assessment"]["alerts"],
                      "package": str(Path(args.output) / "alert_package.json"),
                      "source_sha256": result["integrity"]["source_sha256"],
                      "payload_sha256": result["integrity"]["payload_sha256"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
