"""Streaming GeoTIFF analysis: bounded-memory CPU clustering and provenance."""
from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
import json
import math
import os
from pathlib import Path
import platform
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image
import rasterio
from rasterio.enums import Resampling
from sklearn.cluster import MiniBatchKMeans

from .raster_windows import iter_raster_windows, resolve_window_layout, sha256_file

PREVIEW_MAX_SIDE = 768
MAX_UPLOAD_BYTES = max(1, int(os.getenv("AURORA_MAX_UPLOAD_MB", "100"))) * 1024 * 1024
PALETTE = np.array([
    [24, 202, 166], [31, 145, 232], [243, 181, 63], [211, 91, 152],
    [157, 126, 245], [238, 105, 72], [109, 194, 82], [92, 105, 125],
], dtype=np.uint8)


def _stretch(values: np.ndarray, low: float, high: float) -> np.ndarray:
    values = np.asarray(values, dtype=np.float32)
    if not math.isfinite(low) or not math.isfinite(high) or high <= low:
        return np.zeros(values.shape, dtype=np.uint8)
    scaled = np.clip((values - low) / (high - low), 0, 1)
    scaled[~np.isfinite(values)] = 0
    return (scaled * 255).astype(np.uint8)


def _preview_rgb(dataset, indexes: tuple[int, ...], lows, highs) -> Image.Image:
    scale = min(1.0, PREVIEW_MAX_SIDE / max(dataset.width, dataset.height))
    out_h = max(1, round(dataset.height * scale))
    out_w = max(1, round(dataset.width * scale))
    raw = dataset.read(
        indexes=list(indexes), out_shape=(len(indexes), out_h, out_w),
        masked=True, resampling=Resampling.average, out_dtype="float32",
    ).filled(np.nan)
    channels = [_stretch(raw[i], lows[i], highs[i]) for i in range(len(indexes))]
    if len(channels) >= 3:
        rgb = np.stack(channels[:3], axis=-1)
    else:
        rgb = np.repeat(channels[0][:, :, None], 3, axis=2)
    return Image.fromarray(rgb, mode="RGB")


def _json_safe(value):
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    return value


def run_geotiff_analysis(path: str, n_clusters: int = 5, index_type: str | None = None,
                         band_a: int | None = None, band_b: int | None = None,
                         block_size: int = 512, sample_limit: int = 100_000):
    """Analyze GeoTIFF in two passes; peak raster memory is bounded by one window."""
    source = Path(path)
    if not source.is_file():
        raise ValueError("Arquivo não encontrado.")
    if source.stat().st_size <= 0 or source.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError("O arquivo está vazio ou excede o limite padrão de 100 MB (configurável por AURORA_MAX_UPLOAD_MB).")
    if not 2 <= int(n_clusters) <= 8:
        raise ValueError("Escolha entre 2 e 8 grupos.")
    if block_size < 32 or sample_limit < 100:
        raise ValueError("Configuração de processamento inválida.")

    started = datetime.now(timezone.utc)
    rng = np.random.default_rng(42)
    sample = np.empty((0, 0), dtype=np.float32)
    sample_keys = np.empty((0,), dtype=np.float64)
    sample_count = 0
    valid_count = 0
    total_count = 0

    with rasterio.open(source) as ds:
        if ds.count < 1:
            raise ValueError("GeoTIFF sem bandas.")
        indexes = tuple(range(1, min(ds.count, 3) + 1))
        window_height, window_width, window_strategy = resolve_window_layout(
            source, block_size=block_size, indexes=indexes
        )
        if index_type:
            kind = index_type.upper()
            if kind == "NDWI":
                kind = "MNDWI"  # backward-compatible alias for Green-SWIR
            if kind not in {"NDVI", "MNDWI"}:
                raise ValueError("Índice não reconhecido. Use NDVI ou MNDWI.")
            if band_a is None or band_b is None:
                raise ValueError("Informe as duas bandas do índice.")
            a, b = int(band_a), int(band_b)
            if a < 1 or b < 1 or a > ds.count or b > ds.count or a == b:
                raise ValueError(f"Informe duas bandas diferentes entre 1 e {ds.count}.")
        else:
            kind = None
            a = b = None

        # Pass 1: bounded sample and valid-pixel count.
        for item in iter_raster_windows(source, block_size=block_size, indexes=indexes):
            pixels = item.data.reshape(-1, len(indexes))
            valid = np.isfinite(pixels).all(axis=1)
            valid_pixels = pixels[valid]
            total_count += pixels.shape[0]
            valid_count += valid_pixels.shape[0]
            if valid_pixels.size:
                # Draw a uniform candidate sample inside this window, then use
                # weighted reservoir keys so windows contribute in proportion
                # to their valid-pixel population rather than equally.
                take = min(2048, len(valid_pixels))
                chosen = valid_pixels[rng.choice(len(valid_pixels), size=take, replace=False)]
                sample_count += len(chosen)
                window_weight = len(valid_pixels) / take
                candidate_keys = np.log(
                    np.maximum(rng.random(take), np.finfo(np.float64).tiny)
                ) / window_weight
                if sample.size == 0:
                    sample = chosen
                    sample_keys = candidate_keys
                else:
                    sample = np.concatenate((sample, chosen), axis=0)
                    sample_keys = np.concatenate((sample_keys, candidate_keys), axis=0)
                if len(sample) > sample_limit:
                    keep = np.argpartition(sample_keys, -sample_limit)[-sample_limit:]
                    sample = sample[keep]
                    sample_keys = sample_keys[keep]

        if sample.size == 0:
            raise ValueError("O GeoTIFF não contém pixels válidos nas bandas selecionadas.")
        lows = np.percentile(sample, 2, axis=0)
        highs = np.percentile(sample, 98, axis=0)
        scaled_sample = np.stack([
            _stretch(sample[:, i], float(lows[i]), float(highs[i]))
            for i in range(sample.shape[1])
        ], axis=1).astype(np.float32)
        unique = np.unique(scaled_sample, axis=0)
        effective = min(int(n_clusters), len(unique))
        if effective < 2:
            raise ValueError("A imagem é uniforme; não foi possível formar grupos distintos.")
        model = MiniBatchKMeans(
            n_clusters=effective, random_state=42, n_init=3,
            batch_size=2048, max_iter=80,
        )
        model.fit(scaled_sample)

        original_preview = _preview_rgb(ds, indexes, lows, highs)
        profile = ds.profile.copy()
        profile.update(
            driver="GTiff", count=1, dtype="uint8", nodata=255,
            compress="deflate", tiled=True, blockxsize=256, blockysize=256,
            photometric="MINISBLACK",
        )
        temp_dir = tempfile.mkdtemp(prefix="aurora-geotiff-")
        mask_path = os.path.join(temp_dir, "cluster_mask.tif")
        index_path = os.path.join(temp_dir, "spectral_index.tif") if kind else None
        counts = np.zeros(effective, dtype=np.int64)
        rgb_sums = np.zeros((effective, 3), dtype=np.float64)
        index_stats = {"count": 0, "sum": 0.0, "min": float("inf"), "max": float("-inf")}
        index_profile = ds.profile.copy()
        if kind:
            index_profile.update(driver="GTiff", count=1, dtype="float32", nodata=np.nan,
                                 compress="deflate", tiled=True, blockxsize=256, blockysize=256,
                                 photometric="MINISBLACK")

        # Pass 2: predict and write each output window, never allocating full-scene arrays.
        with rasterio.open(mask_path, "w", **profile) as mask_ds:
            index_ds_context = rasterio.open(index_path, "w", **index_profile) if kind else None
            try:
                for item in iter_raster_windows(source, block_size=block_size, indexes=indexes):
                    pixels = item.data.reshape(-1, len(indexes))
                    valid = np.isfinite(pixels).all(axis=1)
                    labels_flat = np.full(len(pixels), 255, dtype=np.uint8)
                    if valid.any():
                        transformed = np.stack([
                            _stretch(pixels[valid, i], float(lows[i]), float(highs[i]))
                            for i in range(len(indexes))
                        ], axis=1).astype(np.float32)
                        labels = model.predict(transformed)
                        labels_flat[valid] = labels.astype(np.uint8)
                        counts += np.bincount(labels, minlength=effective)
                        # Aggregate all cluster channels with bincount instead of
                        # allocating one boolean mask per cluster and window.
                        display_values = (
                            transformed[:, :3]
                            if transformed.shape[1] >= 3
                            else np.repeat(transformed[:, :1], 3, axis=1)
                        )
                        for channel in range(3):
                            rgb_sums[:, channel] += np.bincount(
                                labels,
                                weights=display_values[:, channel],
                                minlength=effective,
                            )
                    mask_ds.write(labels_flat.reshape(item.data.shape[:2]), 1, window=item.window)

                    if kind:
                        pair = ds.read([a, b], window=item.window, out_dtype="float32", masked=True).filled(np.nan)
                        x, y = pair[0], pair[1]
                        denom = x + y
                        valid_index = np.isfinite(x) & np.isfinite(y) & np.isfinite(denom) & (np.abs(denom) > 1e-8)
                        out = np.full(x.shape, np.nan, dtype=np.float32)
                        out[valid_index] = np.clip((x[valid_index] - y[valid_index]) / denom[valid_index], -1, 1)
                        finite = out[np.isfinite(out)]
                        if finite.size:
                            index_stats["count"] += int(finite.size)
                            index_stats["sum"] += float(finite.sum(dtype=np.float64))
                            index_stats["min"] = min(index_stats["min"], float(finite.min()))
                            index_stats["max"] = max(index_stats["max"], float(finite.max()))
                        index_ds_context.write(out, 1, window=item.window)
            finally:
                if index_ds_context:
                    index_ds_context.close()

        # Read only a bounded preview from the derived mask.
        with rasterio.open(mask_path) as mask_ds:
            scale = min(1.0, PREVIEW_MAX_SIDE / max(ds.width, ds.height))
            out_h, out_w = max(1, round(ds.height * scale)), max(1, round(ds.width * scale))
            labels_preview = mask_ds.read(1, out_shape=(out_h, out_w), resampling=Resampling.nearest)
        mask_rgb = np.zeros((out_h, out_w, 3), dtype=np.uint8)
        valid_preview = labels_preview != 255
        mask_rgb[valid_preview] = PALETTE[labels_preview[valid_preview] % len(PALETTE)]
        mask_image = Image.fromarray(mask_rgb, mode="RGB")
        overlay = Image.blend(original_preview, mask_image, alpha=0.48)

        index_image = None
        index_summary = None
        if kind:
            with rasterio.open(index_path) as idx_ds:
                index_preview = idx_ds.read(1, out_shape=(out_h, out_w), resampling=Resampling.average)
            scaled = np.clip((np.nan_to_num(index_preview, nan=0.0) + 1.0) * 127.5, 0, 255).astype(np.uint8)
            ramp = np.stack([scaled, np.minimum(255, 2 * np.abs(scaled.astype(np.int16) - 127)).astype(np.uint8), 255-scaled], axis=-1)
            index_image = Image.fromarray(ramp, mode="RGB")
            index_summary = {
                "index": kind, "formula": "(NIR - Red) / (NIR + Red)" if kind == "NDVI" else "(Green - SWIR) / (Green + SWIR)",
                "band_a_1_based": a, "band_b_1_based": b,
                "meaning_of_bands": "A semântica das bandas foi definida pelo usuário e não é inferida pelo sistema.",
                "index_definition": "NDVI uses NIR and Red; MNDWI uses Green and SWIR. Confirm sensor-specific band mapping and radiometric calibration.",
                "min": round(index_stats["min"], 5) if index_stats["count"] else None,
                "max": round(index_stats["max"], 5) if index_stats["count"] else None,
                "mean": round(index_stats["sum"] / index_stats["count"], 5) if index_stats["count"] else None,
                "valid_pixel_fraction": round(index_stats["count"] / total_count, 6) if total_count else 0,
                "caveat": "Transformação exploratória; não comprova condição ambiental ou classe de cobertura do solo.",
            }

        clusters = []
        for i in range(effective):
            n = int(counts[i])
            mean = (rgb_sums[i] / n).round(1).tolist() if n else [0.0, 0.0, 0.0]
            clusters.append({
                "cluster_id": i,
                "pixel_share": round(n / max(1, valid_count), 6),
                "mean_display_rgb": mean,
                "interpretation": "Grupo visual não rotulado; não representa uma classe temática validada.",
            })

        nodata_value = ds.nodata
        if nodata_value is not None and not math.isfinite(float(nodata_value)):
            nodata_value = None
        metadata = {
            "file_name": source.name, "file_size_bytes": source.stat().st_size,
            "sha256": sha256_file(source), "crs": str(ds.crs) if ds.crs else None,
            "bounds": list(ds.bounds), "resolution": list(ds.res),
            "band_count": ds.count, "width": ds.width, "height": ds.height,
            "nodata": nodata_value, "source_tags": {str(k): str(v) for k, v in ds.tags().items()},
            "acquisition_date": ds.tags().get("TIFFTAG_DATETIME") or ds.tags().get("DATE_ACQUIRED"),
        }
        transform = list(ds.transform.to_gdal())
        crs = str(ds.crs) if ds.crs else None

    elapsed = (datetime.now(timezone.utc) - started).total_seconds()
    report = {
        "schema_version": "1.2.0",
        "project": "AURORA GEOINTELLIGENCE XAI",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy_version": np.__version__,
            "rasterio_version": rasterio.__version__,
        },
        "input": metadata,
        "preprocessing": {
            "mode": "windowed_geotiff", "block_size": block_size,
            "window_height": window_height, "window_width": window_width,
            "window_strategy": window_strategy,
            "sample_limit": sample_limit, "sample_seed": 42,
            "sampled_pixels_before_cap": sample_count,
            "sampling_strategy": "weighted_reservoir_by_window_valid_pixel_count",
            "display_bands_1_based": list(indexes),
            "stretch_percentiles": [2, 98],
        },
        "execution": {
            "algorithm": "scikit-learn MiniBatchKMeans",
            "random_state": 42, "elapsed_seconds": round(elapsed, 4),
            "total_pixels": total_count, "valid_pixels": valid_count,
            "invalid_pixels": total_count - valid_count,
            "window_count": math.ceil(int(metadata["width"]) / window_width) * math.ceil(int(metadata["height"]) / window_height),
            "window_height": window_height, "window_width": window_width,
            "window_strategy": window_strategy,
            "memory_strategy": "two-pass windowed I/O; bounded sample; no full-scene raster array",
            "aggregation": "vectorized_numpy_bincount_per_channel",
            "archive_strategy": "precompressed TIFF and PNG payloads stored without redundant ZIP compression",
            "output_crs": crs, "output_transform": transform,
        },
        "analysis": {
            "algorithm": "scikit-learn MiniBatchKMeans", "random_state": 42,
            "requested_clusters": int(n_clusters), "effective_clusters": effective,
            "clusters": clusters,
        },
        "spectral_index": index_summary,
        "validation": {"reference_labels_available": False, "scientific_accuracy_claimed": False, "metrics": None},
        "limitations": [
            "Unsupervised clusters are arbitrary visual groups, not semantic land-cover labels.",
            "The bounded sample is used to fit MiniBatchKMeans; inference is applied to all valid pixels by window.",
            "A validation dataset with reference annotations was not supplied.",
            "Spectral index interpretation depends on correct user-selected bands and calibrated input data.",
            "Preview images are resampled visual summaries; derived cluster and index GeoTIFFs preserve the source CRS and transform.",
        ],
    }
    report_json = json.dumps(report, ensure_ascii=False, indent=2, default=_json_safe)
    temp_zip = tempfile.NamedTemporaryFile(prefix="aurora-analysis-", suffix=".zip", delete=False)
    temp_zip.close()
    # TIFFs are already DEFLATE-compressed and PNGs are internally compressed.
    # Store these payloads in ZIP to avoid spending CPU recompressing them.
    with zipfile.ZipFile(temp_zip.name, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr("analysis_report.json", report_json, compress_type=zipfile.ZIP_DEFLATED)
        for filename, image in (("original_preview.png", original_preview), ("cluster_mask_preview.png", mask_image), ("overlay.png", overlay), ("spectral_index_preview.png", index_image)):
            if image is not None:
                stream = BytesIO()
                image.save(stream, format="PNG", optimize=False)
                archive.writestr(filename, stream.getvalue(), compress_type=zipfile.ZIP_STORED)
        archive.write(mask_path, "cluster_mask_georeferenced.tif", compress_type=zipfile.ZIP_STORED)
        if index_path:
            archive.write(index_path, "spectral_index_georeferenced.tif", compress_type=zipfile.ZIP_STORED)
    for generated in (mask_path, index_path):
        if generated and os.path.exists(generated):
            os.unlink(generated)
    try:
        os.rmdir(temp_dir)
    except OSError:
        pass
    return original_preview, overlay, index_image, temp_zip.name, report_json
