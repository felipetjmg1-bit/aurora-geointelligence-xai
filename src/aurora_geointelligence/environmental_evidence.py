"""Environmental evidence primitives with explicit uncertainty and provenance.

These functions generate indicators and change evidence, not autonomous
environmental decisions. Inputs must be calibrated and scientifically comparable.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.windows import Window


def normalized_difference(a: np.ndarray, b: np.ndarray, *, epsilon: float = 1e-8) -> np.ndarray:
    """Compute (a-b)/(a+b), preserving invalid pixels as NaN."""
    if epsilon <= 0 or not math.isfinite(epsilon):
        raise ValueError("epsilon deve ser positivo e finito.")
    x = np.asarray(a, dtype=np.float32)
    y = np.asarray(b, dtype=np.float32)
    if x.shape != y.shape:
        raise ValueError("As bandas devem ter a mesma dimensão.")
    denominator = x + y
    valid = np.isfinite(x) & np.isfinite(y) & np.isfinite(denominator) & (np.abs(denominator) > epsilon)
    result = np.full(x.shape, np.nan, dtype=np.float32)
    result[valid] = np.clip((x[valid] - y[valid]) / denominator[valid], -1.0, 1.0)
    return result


def classify_thresholds(
    values: np.ndarray,
    *,
    lower: float,
    upper: float,
    uncertainty_margin: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    """Classify a numeric indicator using project-defined thresholds.

    Codes: 0 below lower, 1 within [lower, upper], 2 above upper, 255 invalid.
    The uncertainty mask flags valid values near either decision threshold.
    Thresholds are not universal ecological reference values.
    """
    if not all(math.isfinite(v) for v in (lower, upper, uncertainty_margin)):
        raise ValueError("Limites e margem devem ser finitos.")
    if lower >= upper or uncertainty_margin < 0:
        raise ValueError("Exige lower < upper e margem não negativa.")
    array = np.asarray(values, dtype=np.float32)
    valid = np.isfinite(array)
    classes = np.full(array.shape, 255, dtype=np.uint8)
    classes[valid & (array < lower)] = 0
    classes[valid & (array >= lower) & (array <= upper)] = 1
    classes[valid & (array > upper)] = 2
    uncertain = valid & (
        (np.abs(array - lower) <= uncertainty_margin)
        | (np.abs(array - upper) <= uncertainty_margin)
    )
    return classes, uncertain


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pixel_area_hectares(dataset) -> float | None:
    crs = dataset.crs
    if crs is None or not crs.is_projected:
        return None
    axes = crs.axis_info
    if not axes or not axes[0].unit_conversion_factor:
        return None
    factor = float(axes[0].unit_conversion_factor)
    transform = dataset.transform
    area_native = abs(transform.a * transform.e - transform.b * transform.d)
    return area_native * factor * factor / 10_000.0


def inspect_raster(path: str | Path, *, bands: tuple[int, ...] | None = None,
                   block_size: int = 512) -> dict[str, Any]:
    """Create a windowed data-quality/provenance report for selected bands."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32.")
    with rasterio.open(source) as ds:
        selected = bands or tuple(range(1, ds.count + 1))
        if not selected or any(index < 1 or index > ds.count for index in selected):
            raise ValueError("Índices de bandas fora do intervalo do raster.")
        total = ds.width * ds.height
        valid_count = 0
        per_band: dict[str, dict[str, float | int | None]] = {
            str(index): {"valid_pixels": 0, "min": None, "max": None, "mean": None}
            for index in selected
        }
        sums = {index: 0.0 for index in selected}
        mins = {index: math.inf for index in selected}
        maxs = {index: -math.inf for index in selected}
        counts = {index: 0 for index in selected}
        for row in range(0, ds.height, block_size):
            for col in range(0, ds.width, block_size):
                window = Window(col, row, min(block_size, ds.width-col), min(block_size, ds.height-row))
                block = ds.read(list(selected), window=window, masked=True, out_dtype="float32")
                masks = np.ma.getmaskarray(block)
                common_valid = ~masks.any(axis=0) & np.isfinite(block.filled(np.nan)).all(axis=0)
                valid_count += int(common_valid.sum())
                for offset, index in enumerate(selected):
                    values = block[offset].filled(np.nan)
                    valid = np.isfinite(values) & ~masks[offset]
                    sample = values[valid]
                    if sample.size:
                        counts[index] += int(sample.size)
                        sums[index] += float(sample.sum(dtype=np.float64))
                        mins[index] = min(mins[index], float(sample.min()))
                        maxs[index] = max(maxs[index], float(sample.max()))
        for index in selected:
            per_band[str(index)] = {
                "valid_pixels": counts[index],
                "min": mins[index] if counts[index] else None,
                "max": maxs[index] if counts[index] else None,
                "mean": sums[index] / counts[index] if counts[index] else None,
            }
        return {
            "schema_version": "1.0.0",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "source": {
                "file_name": source.name, "size_bytes": source.stat().st_size,
                "sha256": _sha256(source), "width": ds.width, "height": ds.height,
                "band_count": ds.count, "crs": str(ds.crs) if ds.crs else None,
                "is_projected": bool(ds.crs and ds.crs.is_projected),
                "transform": list(ds.transform), "bounds": list(ds.bounds),
                "resolution": list(ds.res), "dtypes": list(ds.dtypes),
                "nodata": ds.nodata, "scales": list(ds.scales), "offsets": list(ds.offsets),
                "descriptions": list(ds.descriptions), "units": list(ds.units),
                "tags": {str(k): str(v) for k, v in ds.tags().items()},
            },
            "quality": {
                "selected_bands_1_based": list(selected),
                "joint_valid_pixels": valid_count,
                "total_pixels": total,
                "joint_valid_fraction": valid_count / total if total else 0.0,
                "per_band_statistics": per_band,
                "pixel_area_hectares": _pixel_area_hectares(ds),
            },
            "limitations": [
                "A valid-data mask does not detect clouds, haze, shadows, saturation or atmospheric contamination.",
                "Radiometric calibration and sensor-specific preprocessing must be verified independently.",
                "Geographic CRS pixel area is not reported in hectares by this function.",
            ],
        }


def compare_aligned_rasters(
    before_path: str | Path,
    after_path: str | Path,
    delta_output_path: str | Path,
    change_output_path: str | Path,
    *,
    band: int = 1,
    threshold: float = 0.1,
    block_size: int = 512,
) -> dict[str, Any]:
    """Windowed numeric change detection for strictly aligned single-band inputs.

    Positive/negative delta is a numeric difference only. It is not attribution
    to a cause or proof of environmental degradation/improvement.
    """
    before_file, after_file = Path(before_path), Path(after_path)
    delta_file, change_file = Path(delta_output_path), Path(change_output_path)
    if not before_file.is_file() or not after_file.is_file():
        raise FileNotFoundError("As duas cenas de entrada devem existir.")
    if threshold <= 0 or not math.isfinite(threshold):
        raise ValueError("threshold deve ser positivo e finito.")
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32.")
    delta_file.parent.mkdir(parents=True, exist_ok=True)
    change_file.parent.mkdir(parents=True, exist_ok=True)

    with rasterio.open(before_file) as before, rasterio.open(after_file) as after:
        if band < 1 or band > before.count or band > after.count:
            raise ValueError("Banda solicitada não existe nas duas cenas.")
        if (before.width, before.height, before.crs, before.transform) != (
            after.width, after.height, after.crs, after.transform
        ):
            raise ValueError("Cenas não estão alinhadas: dimensões, CRS e transform devem ser idênticos.")
        if before.crs is None:
            raise ValueError("As cenas precisam declarar CRS.")
        delta_profile = before.profile.copy()
        delta_profile.update(driver="GTiff", count=1, dtype="float32", nodata=np.nan,
                             compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        change_profile = before.profile.copy()
        change_profile.update(driver="GTiff", count=1, dtype="uint8", nodata=255,
                              compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        valid_count = changed_count = 0
        delta_sum = 0.0
        delta_min, delta_max = math.inf, -math.inf
        for row in range(0, before.height, block_size):
            for col in range(0, before.width, block_size):
                window = Window(col, row, min(block_size, before.width-col), min(block_size, before.height-row))
                left = before.read(band, window=window, masked=True, out_dtype="float32")
                right = after.read(band, window=window, masked=True, out_dtype="float32")
                x, y = left.filled(np.nan), right.filled(np.nan)
                valid = (~np.ma.getmaskarray(left) & ~np.ma.getmaskarray(right)
                         & np.isfinite(x) & np.isfinite(y))
                delta = np.full(x.shape, np.nan, dtype=np.float32)
                delta[valid] = y[valid] - x[valid]
                change = np.full(x.shape, 255, dtype=np.uint8)
                change[valid] = (np.abs(delta[valid]) >= threshold).astype(np.uint8)
                sample = delta[valid]
                if sample.size:
                    valid_count += int(sample.size)
                    changed_count += int(np.count_nonzero(change[valid]))
                    delta_sum += float(sample.sum(dtype=np.float64))
                    delta_min = min(delta_min, float(sample.min()))
                    delta_max = max(delta_max, float(sample.max()))
                delta_writer.write(delta, 1, window=window)
                change_writer.write(change, 1, window=window)
        # writers are closed before returning; see context below
        area_ha = _pixel_area_hectares(before)
        total = before.width * before.height

    return {
        "schema_version": "1.0.0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "after_minus_before_absolute_threshold",
        "threshold": threshold, "band_1_based": band,
        "before": {"file_name": before_file.name, "sha256": _sha256(before_file)},
        "after": {"file_name": after_file.name, "sha256": _sha256(after_file)},
        "grid": {"width": before.width, "height": before.height, "crs": str(before.crs),
                 "transform": list(before.transform), "pixel_area_hectares": area_ha},
        "statistics": {
            "valid_pixels": valid_count, "total_pixels": total,
            "changed_pixels": changed_count,
            "changed_fraction_of_valid": changed_count / valid_count if valid_count else None,
            "mean_delta": delta_sum / valid_count if valid_count else None,
            "min_delta": delta_min if valid_count else None,
            "max_delta": delta_max if valid_count else None,
            "changed_area_hectares": changed_count * area_ha if area_ha is not None else None,
        },
        "outputs": {"delta_raster": str(delta_file), "change_mask": str(change_file)},
        "limitations": [
            "This is numeric band differencing, not a validated land-cover or ecological change classifier.",
            "Input scenes must already be co-registered and radiometrically comparable.",
            "Seasonality, illumination, atmospheric effects, sensor differences and residual misregistration can create apparent change.",
            "Threshold is user-defined and requires domain-specific calibration and independent validation.",
        ],
    }


def run_change_detection(*args, **kwargs) -> dict[str, Any]:
    """Create both output rasters and return a JSON-safe provenance report."""
    before_path, after_path, delta_path, mask_path = args[:4]
    with rasterio.open(before_path) as before:
        profile = before.profile.copy()
        height, width = before.height, before.width
    # Output writers are opened here so partial outputs are closed on exceptions.
    with rasterio.open(before_path) as before, rasterio.open(after_path) as after:
        if (before.width, before.height, before.crs, before.transform) != (
            after.width, after.height, after.crs, after.transform
        ):
            raise ValueError("Cenas não estão alinhadas: dimensões, CRS e transform devem ser idênticos.")
        delta_profile = profile.copy()
        delta_profile.update(driver="GTiff", count=1, dtype="float32", nodata=np.nan,
                             compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        mask_profile = profile.copy()
        mask_profile.update(driver="GTiff", count=1, dtype="uint8", nodata=255,
                            compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        with rasterio.open(delta_path, "w", **delta_profile) as delta_writer, rasterio.open(mask_path, "w", **mask_profile) as change_writer:
            return _compare_open_datasets(before, after, delta_writer, change_writer,
                                          before_path, after_path, delta_path, mask_path, **kwargs)


def _compare_open_datasets(before, after, delta_writer, change_writer, before_path, after_path,
                           delta_path, mask_path, *, band=1, threshold=0.1, block_size=512):
    if threshold <= 0 or not math.isfinite(threshold) or block_size < 32:
        raise ValueError("threshold deve ser positivo e block_size >= 32.")
    if band < 1 or band > before.count or band > after.count:
        raise ValueError("Banda solicitada não existe nas duas cenas.")
    if before.crs is None:
        raise ValueError("As cenas precisam declarar CRS.")
    valid_count = changed_count = 0
    delta_sum, delta_min, delta_max = 0.0, math.inf, -math.inf
    for row in range(0, before.height, block_size):
        for col in range(0, before.width, block_size):
            window = Window(col, row, min(block_size, before.width-col), min(block_size, before.height-row))
            left = before.read(band, window=window, masked=True, out_dtype="float32")
            right = after.read(band, window=window, masked=True, out_dtype="float32")
            x, y = left.filled(np.nan), right.filled(np.nan)
            valid = (~np.ma.getmaskarray(left) & ~np.ma.getmaskarray(right)
                     & np.isfinite(x) & np.isfinite(y))
            delta = np.full(x.shape, np.nan, dtype=np.float32)
            delta[valid] = y[valid] - x[valid]
            change = np.full(x.shape, 255, dtype=np.uint8)
            change[valid] = (np.abs(delta[valid]) >= threshold).astype(np.uint8)
            sample = delta[valid]
            if sample.size:
                valid_count += int(sample.size)
                changed_count += int(np.count_nonzero(change[valid]))
                delta_sum += float(sample.sum(dtype=np.float64))
                delta_min = min(delta_min, float(sample.min()))
                delta_max = max(delta_max, float(sample.max()))
            delta_writer.write(delta, 1, window=window)
            change_writer.write(change, 1, window=window)
    area_ha = _pixel_area_hectares(before)
    return {
        "schema_version": "1.0.0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "after_minus_before_absolute_threshold",
        "threshold": threshold, "band_1_based": band,
        "before": {"file_name": Path(before_path).name, "sha256": _sha256(Path(before_path))},
        "after": {"file_name": Path(after_path).name, "sha256": _sha256(Path(after_path))},
        "grid": {"width": before.width, "height": before.height, "crs": str(before.crs),
                 "transform": list(before.transform), "pixel_area_hectares": area_ha},
        "statistics": {
            "valid_pixels": valid_count, "total_pixels": before.width * before.height,
            "changed_pixels": changed_count,
            "changed_fraction_of_valid": changed_count / valid_count if valid_count else None,
            "mean_delta": delta_sum / valid_count if valid_count else None,
            "min_delta": delta_min if valid_count else None,
            "max_delta": delta_max if valid_count else None,
            "changed_area_hectares": changed_count * area_ha if area_ha is not None else None,
        },
        "outputs": {"delta_raster": str(delta_path), "change_mask": str(mask_path)},
        "limitations": [
            "Numeric band differencing is not a validated land-cover or ecological change classifier.",
            "Input scenes must be co-registered and radiometrically comparable.",
            "Seasonality, illumination, atmospheric effects, sensor differences and residual misregistration can create apparent change.",
            "Threshold is user-defined and requires domain-specific calibration and independent validation.",
        ],
    }
