"""Spatial holdout agreement against an external categorical reference raster.

This is a cartographic agreement experiment, not field-truth validation.
The unsupervised model and cluster-to-class calibration use the western half;
the eastern half is held out for scoring.
"""
import hashlib
import json

import numpy as np
import rasterio
from affine import Affine
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds
from rasterio.windows import Window, from_bounds
from sklearn.cluster import MiniBatchKMeans
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, confusion_matrix,
    f1_score, precision_recall_fscore_support,
)
from .raster import read_scene


def _reference_on_scene_grid(reference_path, scene_meta, shape, reference_nodata):
    with rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        GDAL_HTTP_MULTIRANGE="YES",
        CPL_VSIL_CURL_USE_HEAD="NO",
        GDAL_HTTP_USERAGENT=(
            "AuroraGeoIntelligenceXAI/0.2 "
            "(https://github.com/felipetjmg1-bit/aurora-geointelligence-xai)"
        ),
    ):
        with rasterio.open(str(reference_path)) as reference:
            if reference.crs is None or scene_meta["crs"] is None:
                raise ValueError("CRS ausente na cena ou no raster de referência.")
            bounds = transform_bounds(
                scene_meta["crs"], reference.crs, *scene_meta["bounds"], densify_pts=21
            )
            window = from_bounds(*bounds, transform=reference.transform)
            window = window.round_offsets().round_lengths()
            window = window.intersection(Window(0, 0, reference.width, reference.height))
            if window.width <= 0 or window.height <= 0:
                raise ValueError("Raster de referência não cobre a área da cena.")
            masked = reference.read(1, window=window, masked=True)
            src_nodata = reference.nodata
            if src_nodata is None:
                src_nodata = reference_nodata
            source = masked.filled(src_nodata)
            mask_bytes = np.ma.getmaskarray(masked).astype(np.uint8, copy=False).tobytes()
            hash_context = {
                "crs": str(reference.crs),
                "window": [int(window.col_off), int(window.row_off),
                           int(window.width), int(window.height)],
                "window_transform": list(reference.window_transform(window))[:6],
                "nodata": src_nodata,
                "dtype": str(source.dtype),
            }
            reference_digest = hashlib.sha256()
            reference_digest.update(json.dumps(
                hash_context, sort_keys=True, separators=(",", ":")
            ).encode("utf-8"))
            reference_digest.update(np.ascontiguousarray(source).tobytes())
            reference_digest.update(mask_bytes)
            destination = np.full(shape, reference_nodata, dtype=np.int32)
            reproject(
                source=source, destination=destination,
                src_transform=reference.window_transform(window), src_crs=reference.crs,
                src_nodata=src_nodata,
                dst_transform=Affine(*scene_meta["transform"]), dst_crs=scene_meta["crs"],
                dst_nodata=reference_nodata, resampling=Resampling.nearest,
            )
            metadata = {
                "crs": str(reference.crs),
                "bounds": [float(value) for value in reference.bounds],
                "resolution": [
                    abs(float(reference.transform.a)), abs(float(reference.transform.e))
                ],
                "nodata": reference.nodata, "driver": reference.driver,
                "window_pixels": [int(window.width), int(window.height)],
                "source": str(reference_path),
                "source_window_sha256": reference_digest.hexdigest(),
                "source_window_hash_scope": (
                    "SHA-256 of the exact source pixel window, mask and window metadata; "
                    "not a hash of the full national GeoTIFF"
                ),
            }
    return destination, metadata


def validate_clusters_against_reference(
    scene_path, reference_path, band_map, clusters=4, random_state=42, reference_nodata=0
):
    """Fit clusters in the west half, calibrate IDs there, and score the east half."""
    if not 2 <= int(clusters) <= 8:
        raise ValueError("clusters deve estar entre 2 e 8.")
    bands, scene_meta = read_scene(scene_path, band_map, max_pixels=4_000_000)
    names = list(band_map)
    height, width = next(iter(bands.values())).shape
    features = np.column_stack([bands[name].reshape(-1) for name in names]).astype(
        np.float32, copy=False
    )
    reference, reference_meta = _reference_on_scene_grid(
        reference_path, scene_meta, (height, width), int(reference_nodata)
    )
    reference_flat = reference.reshape(-1)
    valid_features = np.isfinite(features).all(axis=1)
    x_coordinates = np.tile(np.arange(width), height)
    west = x_coordinates < width // 2
    east = ~west
    train_mask = valid_features & west & (reference_flat != int(reference_nodata))
    test_mask = valid_features & east & (reference_flat != int(reference_nodata))
    if int(train_mask.sum()) < clusters * 10:
        raise ValueError("Amostras válidas insuficientes na metade oeste para calibrar clusters.")
    if int(test_mask.sum()) < 10:
        raise ValueError("Amostras válidas insuficientes na metade leste para avaliação.")

    train = features[train_mask]
    mean = train.mean(axis=0)
    std = np.maximum(train.std(axis=0), 1e-6)
    train_scaled = (train - mean) / std
    model = MiniBatchKMeans(
        n_clusters=int(clusters), random_state=int(random_state), n_init=3,
        batch_size=min(2048, max(256, int(clusters) * 32)),
        max_iter=100, reassignment_ratio=0.0,
    )
    train_clusters = model.fit_predict(train_scaled)
    test_clusters = model.predict((features[test_mask] - mean) / std)
    train_reference = reference_flat[train_mask].astype(np.int64)
    test_reference = reference_flat[test_mask].astype(np.int64)

    cluster_mapping = {}
    for cluster_id in range(int(clusters)):
        values = train_reference[train_clusters == cluster_id]
        if values.size:
            codes, counts = np.unique(values, return_counts=True)
            cluster_mapping[str(cluster_id)] = int(codes[np.argmax(counts)])
        else:
            cluster_mapping[str(cluster_id)] = None

    predictions = np.array([
        cluster_mapping[str(int(cluster_id))]
        if cluster_mapping[str(int(cluster_id))] is not None else -1
        for cluster_id in test_clusters
    ], dtype=np.int64)
    labels = sorted(set(test_reference.tolist()) | set(predictions.tolist()))
    matrix = confusion_matrix(test_reference, predictions, labels=labels)
    precision, recall, f1, support = precision_recall_fscore_support(
        test_reference, predictions, labels=labels, zero_division=0
    )
    class_metrics = {
        str(code): {
            "precision": round(float(p), 6), "recall": round(float(r), 6),
            "f1": round(float(score), 6), "support": int(count),
        }
        for code, p, r, score, count in zip(labels, precision, recall, f1, support)
    }
    evaluated = int(test_mask.sum())
    unmapped = int(np.count_nonzero(predictions == -1))
    return {
        "validation_type": "SPATIAL_HOLDOUT_CARTOGRAPHIC_AGREEMENT_NOT_FIELD_TRUTH",
        "reference_product": {
            "name": "MapBiomas Brazil Collection 11, land cover and land use, 2025",
            "year": 2025, "classification_resolution_m": 30,
            "citation": "MapBiomas Brasil, Collection 11, 2025 annual land-cover map.",
            "url": "https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/",
            "metadata": reference_meta,
        },
        "split": {
            "strategy": "spatial_west_east_holdout",
            "calibration_region": "western half of scene",
            "evaluation_region": "eastern half of scene",
            "calibration_pixels": int(train_mask.sum()),
            "evaluation_pixels": evaluated,
            "random_state": int(random_state),
            "model_fit_region": "western half only",
        },
        "cluster_to_reference_code": cluster_mapping,
        "metrics": {
            "overall_accuracy": round(float(accuracy_score(test_reference, predictions)), 6),
            "balanced_accuracy": round(float(balanced_accuracy_score(test_reference, predictions)), 6),
            "macro_f1": round(float(f1_score(
                test_reference, predictions, average="macro", zero_division=0
            )), 6),
            "unmapped_prediction_pixels": unmapped,
            "unmapped_prediction_percent": round(100.0 * unmapped / evaluated, 6),
            "confusion_matrix_labels": labels,
            "confusion_matrix": matrix.astype(int).tolist(),
            "per_reference_code": class_metrics,
        },
        "limitations": [
            "MapBiomas é um produto cartográfico de referência, não verdade de campo.",
            "A concordância não demonstra causalidade nem acurácia universal do modelo.",
            "A metade oeste calibra o agrupamento e o mapeamento de clusters; somente a metade leste é pontuada.",
            "A comparação depende de compatibilidade temporal, CRS, alinhamento e legenda da referência.",
            "Códigos de referência sem correspondência na calibração são previstos como -1 e contabilizados como erro.",
        ],
    }
