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


def sentinel2_scl_valid_mask(
    scl: np.ndarray,
    *,
    invalid_classes: tuple[int, ...] = (0, 1, 3, 8, 9, 10, 11),
) -> np.ndarray:
    """Return True for Sentinel-2 L2A SCL pixels not excluded by the policy.

    The default excludes no-data, defective/saturated, cloud-shadow, cloud,
    cirrus and snow/ice classes. Class 7 (unclassified/low-probability cloud)
    remains included by default and should be reviewed for each application.
    This is a scene-classification filter, not a guarantee of cloud-free data.
    """
    values = np.asarray(scl)
    if values.ndim != 2 or not np.issubdtype(values.dtype, np.integer):
        raise ValueError("A banda SCL deve ser uma matriz 2D de inteiros.")
    if np.any(values < 0) or np.any(values > 11):
        raise ValueError("A banda SCL contém códigos fora do intervalo 0 a 11.")
    if any(value < 0 or value > 11 for value in invalid_classes):
        raise ValueError("Classes SCL inválidas devem estar entre 0 e 11.")
    return ~np.isin(values, invalid_classes)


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
    try:
        unit_name, conversion_factor = crs.linear_units_factor
    except (AttributeError, TypeError, ValueError):
        return None
    if not unit_name or not math.isfinite(float(conversion_factor)) or conversion_factor <= 0:
        return None
    factor = float(conversion_factor)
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


def run_change_detection(*args, **kwargs) -> dict[str, Any]:
    """Create both output rasters and return a JSON-safe provenance report."""
    before_path, after_path, delta_path, mask_path = args[:4]
    before_path, after_path = Path(before_path), Path(after_path)
    delta_path, mask_path = Path(delta_path), Path(mask_path)
    input_paths = {before_path.resolve(), after_path.resolve()}
    output_paths = {delta_path.resolve(), mask_path.resolve()}
    if input_paths & output_paths or len(output_paths) != 2:
        raise ValueError("Arquivos de saída devem ser distintos e não podem sobrescrever as cenas de entrada.")
    delta_path.parent.mkdir(parents=True, exist_ok=True)
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(before_path) as before:
        profile = before.profile.copy()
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



def run_sentinel2_ndvi_change(
    before_path: str | Path,
    after_path: str | Path,
    before_ndvi_path: str | Path,
    after_ndvi_path: str | Path,
    delta_ndvi_path: str | Path,
    decline_mask_path: str | Path,
    *,
    red_band: int = 1,
    nir_band: int = 2,
    scl_band: int | None = 3,
    ndvi_drop_threshold: float = 0.2,
    block_size: int = 512,
    invalid_scl_classes: tuple[int, ...] = (0, 1, 3, 8, 9, 10, 11),
) -> dict[str, Any]:
    """Create a windowed two-date Sentinel-2 NDVI evidence package.

    Inputs must be preprocessed, co-registered multiband GeoTIFF stacks on the
    same grid. Red, NIR and optional SCL band indices are 1-based. The output
    mask marks an NDVI decline signal, not deforestation or land-cover change.
    """
    before_path, after_path = Path(before_path), Path(after_path)
    output_paths = [Path(p) for p in (
        before_ndvi_path, after_ndvi_path, delta_ndvi_path, decline_mask_path
    )]
    input_paths = {before_path.resolve(), after_path.resolve()}
    resolved_outputs = [p.resolve() for p in output_paths]
    if len(set(resolved_outputs)) != 4 or input_paths.intersection(resolved_outputs):
        raise ValueError("Saídas devem ser quatro arquivos distintos e não podem sobrescrever as entradas.")
    if not math.isfinite(ndvi_drop_threshold) or not 0 < ndvi_drop_threshold <= 2:
        raise ValueError("O limiar de queda do NDVI deve estar entre 0 e 2.")
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32.")
    for path in output_paths:
        path.parent.mkdir(parents=True, exist_ok=True)

    with rasterio.open(before_path) as before, rasterio.open(after_path) as after:
        if (before.width, before.height, before.crs, before.transform) != (
            after.width, after.height, after.crs, after.transform
        ):
            raise ValueError("Cenas não estão alinhadas: dimensões, CRS e transform devem ser idênticos.")
        if before.crs is None:
            raise ValueError("As cenas precisam declarar CRS.")
        if red_band == nir_band or (scl_band is not None and scl_band in (red_band, nir_band)):
            raise ValueError("Bandas vermelha, NIR e SCL devem ser distintas.")
        required = [red_band, nir_band] + ([scl_band] if scl_band is not None else [])
        if any(index is None or index < 1 or index > before.count for index in required):
            raise ValueError("Bandas selecionadas não existem na cena anterior.")
        if any(index is None or index < 1 or index > after.count for index in required):
            raise ValueError("Bandas selecionadas não existem na cena posterior.")

        profile = before.profile.copy()
        profile.update(driver="GTiff", count=1, dtype="float32", nodata=np.nan,
                       compress="deflate", tiled=True, blockxsize=256, blockysize=256)
        mask_profile = profile.copy()
        mask_profile.update(dtype="uint8", nodata=255)
        writers = [
            rasterio.open(output_paths[0], "w", **profile),
            rasterio.open(output_paths[1], "w", **profile),
            rasterio.open(output_paths[2], "w", **profile),
            rasterio.open(output_paths[3], "w", **mask_profile),
        ]
        valid_count = decline_count = 0
        sum_before = sum_after = math.nan
        sum_before = 0.0
        sum_after = 0.0
        min_delta, max_delta = math.inf, -math.inf
        try:
            for row in range(0, before.height, block_size):
                for col in range(0, before.width, block_size):
                    window = Window(col, row, min(block_size, before.width-col),
                                    min(block_size, before.height-row))
                    arrays = []
                    for ds in (before, after):
                        red = ds.read(red_band, window=window, masked=True, out_dtype="float32")
                        nir = ds.read(nir_band, window=window, masked=True, out_dtype="float32")
                        red_values = red.filled(np.nan) * float(ds.scales[red_band - 1]) + float(ds.offsets[red_band - 1])
                        nir_values = nir.filled(np.nan) * float(ds.scales[nir_band - 1]) + float(ds.offsets[nir_band - 1])
                        denom = nir_values + red_values
                        valid = (~np.ma.getmaskarray(red) & ~np.ma.getmaskarray(nir)
                                 & np.isfinite(red_values) & np.isfinite(nir_values)
                                 & np.isfinite(denom) & (np.abs(denom) > 1e-8))
                        if scl_band is not None:
                            scl = ds.read(scl_band, window=window, masked=True)
                            scl_values = scl.filled(0)
                            valid &= ~np.ma.getmaskarray(scl)
                            if not np.isfinite(scl_values).all() or not np.equal(scl_values, np.floor(scl_values)).all():
                                raise ValueError("A banda SCL deve conter códigos inteiros válidos.")
                            valid &= sentinel2_scl_valid_mask(
                                scl_values.astype(np.int16), invalid_classes=invalid_scl_classes
                            )
                        ndvi = np.full(red_values.shape, np.nan, dtype=np.float32)
                        ndvi[valid] = np.clip(
                            (nir_values[valid] - red_values[valid]) / denom[valid], -1.0, 1.0
                        )
                        arrays.append((ndvi, valid))
                    ndvi_before, valid_before = arrays[0]
                    ndvi_after, valid_after = arrays[1]
                    valid = valid_before & valid_after
                    ndvi_before[~valid] = np.nan
                    ndvi_after[~valid] = np.nan
                    delta = np.full(ndvi_before.shape, np.nan, dtype=np.float32)
                    delta[valid] = ndvi_after[valid] - ndvi_before[valid]
                    mask = np.full(delta.shape, 255, dtype=np.uint8)
                    mask[valid] = (delta[valid] <= -ndvi_drop_threshold).astype(np.uint8)
                    sample = delta[valid]
                    if sample.size:
                        valid_count += int(sample.size)
                        decline_count += int(np.count_nonzero(mask[valid]))
                        sum_before += float(ndvi_before[valid].sum(dtype=np.float64))
                        sum_after += float(ndvi_after[valid].sum(dtype=np.float64))
                        min_delta = min(min_delta, float(sample.min()))
                        max_delta = max(max_delta, float(sample.max()))
                    writers[0].write(ndvi_before, 1, window=window)
                    writers[1].write(ndvi_after, 1, window=window)
                    writers[2].write(delta, 1, window=window)
                    writers[3].write(mask, 1, window=window)
        finally:
            for writer in writers:
                writer.close()

        area_ha = _pixel_area_hectares(before)
        return {
            "schema_version": "1.0.0",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "workflow": "sentinel2_l2a_ndvi_two_date_evidence",
            "interpretation": "NDVI decline signal only; not a deforestation classification.",
            "parameters": {
                "red_band_1_based": red_band, "nir_band_1_based": nir_band,
                "scl_band_1_based": scl_band, "invalid_scl_classes": list(invalid_scl_classes),
                "ndvi_drop_threshold": ndvi_drop_threshold, "block_size": block_size,
                "before_red_scale_offset": [float(before.scales[red_band - 1]), float(before.offsets[red_band - 1])],
                "before_nir_scale_offset": [float(before.scales[nir_band - 1]), float(before.offsets[nir_band - 1])],
                "after_red_scale_offset": [float(after.scales[red_band - 1]), float(after.offsets[red_band - 1])],
                "after_nir_scale_offset": [float(after.scales[nir_band - 1]), float(after.offsets[nir_band - 1])],
            },
            "before": {"file_name": before_path.name, "sha256": _sha256(before_path)},
            "after": {"file_name": after_path.name, "sha256": _sha256(after_path)},
            "grid": {"width": before.width, "height": before.height, "crs": str(before.crs),
                     "transform": list(before.transform), "pixel_area_hectares": area_ha},
            "statistics": {
                "valid_pixels": valid_count, "total_pixels": before.width * before.height,
                "ndvi_decline_pixels": decline_count,
                "ndvi_decline_fraction_of_valid": decline_count / valid_count if valid_count else None,
                "mean_ndvi_before": sum_before / valid_count if valid_count else None,
                "mean_ndvi_after": sum_after / valid_count if valid_count else None,
                "min_ndvi_delta": min_delta if valid_count else None,
                "max_ndvi_delta": max_delta if valid_count else None,
                "ndvi_decline_area_hectares": decline_count * area_ha if area_ha is not None else None,
            },
            "outputs": {
                "ndvi_before": str(output_paths[0]), "ndvi_after": str(output_paths[1]),
                "ndvi_delta": str(output_paths[2]), "ndvi_decline_mask": str(output_paths[3]),
            },
            "limitations": [
                "Inputs must be atmospherically corrected, co-registered and on the same grid.",
                "The SCL mask is a quality filter, not a guarantee of cloud-free observations.",
                "NDVI decline can reflect seasonality, moisture, harvest, fire, phenology or other causes.",
                "This output is not a validated deforestation map and requires independent reference data.",
            ],
        }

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
