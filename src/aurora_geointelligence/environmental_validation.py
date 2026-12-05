"""Independent raster-reference evaluation for binary change signals."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.windows import Window


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def evaluate_change_against_reference(
    predicted_mask_path: str | Path,
    reference_before_path: str | Path,
    reference_after_path: str | Path,
    *,
    forest_class_codes: tuple[int, ...],
    block_size: int = 512,
) -> dict[str, Any]:
    """Evaluate predicted change mask against annual land-cover transitions.

    Reference change is defined as forest class in year 1 and non-forest class
    in year 2. This is only a proxy transition definition; class-code semantics,
    product version, legend and study design must be reviewed by the analyst.
    Predicted mask codes: 1=change, 0=no change, 255=invalid.
    """
    paths = [Path(p) for p in (predicted_mask_path, reference_before_path, reference_after_path)]
    if not forest_class_codes or any(not isinstance(code, int) or code < 0 or code > 255 for code in forest_class_codes):
        raise ValueError("Informe códigos inteiros e não negativos das classes de floresta.")
    if len(set(forest_class_codes)) != len(forest_class_codes):
        raise ValueError("Os códigos de floresta não podem se repetir.")
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32.")

    with rasterio.open(paths[0]) as pred, rasterio.open(paths[1]) as ref_before, rasterio.open(paths[2]) as ref_after:
        grid = lambda ds: (ds.width, ds.height, ds.crs, ds.transform)
        if grid(pred) != grid(ref_before) or grid(pred) != grid(ref_after):
            raise ValueError("Predição e referências precisam ter dimensões, CRS e transform idênticos.")
        if pred.crs is None:
            raise ValueError("Os rasters precisam declarar CRS.")
        if pred.count != 1 or ref_before.count != 1 or ref_after.count != 1:
            raise ValueError("Predição e referências devem ter uma banda.")
        tp = fp = fn = tn = ignored = 0
        for row in range(0, pred.height, block_size):
            for col in range(0, pred.width, block_size):
                window = Window(col, row, min(block_size, pred.width-col), min(block_size, pred.height-row))
                p = pred.read(1, window=window, masked=True)
                b = ref_before.read(1, window=window, masked=True)
                a = ref_after.read(1, window=window, masked=True)
                pv, bv, av = p.filled(255), b.filled(0), a.filled(0)
                valid = (~np.ma.getmaskarray(p) & ~np.ma.getmaskarray(b) & ~np.ma.getmaskarray(a)
                         & np.isin(pv, (0, 1)))
                reference_change = np.isin(bv, forest_class_codes) & ~np.isin(av, forest_class_codes)
                predicted_change = pv == 1
                tp += int(np.count_nonzero(valid & predicted_change & reference_change))
                fp += int(np.count_nonzero(valid & predicted_change & ~reference_change))
                fn += int(np.count_nonzero(valid & ~predicted_change & reference_change))
                tn += int(np.count_nonzero(valid & ~predicted_change & ~reference_change))
                ignored += int(valid.size - np.count_nonzero(valid))

        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = (2 * precision * recall / (precision + recall)) if precision is not None and recall is not None and precision + recall else None
        iou = tp / (tp + fp + fn) if tp + fp + fn else None
        return {
            "schema_version": "1.0.0",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "method": "binary forest-to-nonforest transition comparison",
            "reference_before": {"file_name": paths[1].name, "sha256": _sha256(paths[1])},
            "reference_after": {"file_name": paths[2].name, "sha256": _sha256(paths[2])},
            "prediction": {"file_name": paths[0].name, "sha256": _sha256(paths[0])},
            "forest_class_codes": list(forest_class_codes),
            "confusion_matrix": {"true_positive": tp, "false_positive": fp, "false_negative": fn, "true_negative": tn},
            "metrics": {"precision": precision, "recall": recall, "f1": f1, "iou": iou,
                        "overall_accuracy": (tp + tn) / (tp + fp + fn + tn) if tp + fp + fn + tn else None},
            "evaluated_pixels": tp + fp + fn + tn,
            "ignored_pixels": ignored,
            "limitations": [
                "The forest-to-nonforest transition is a proxy defined by user-supplied class codes.",
                "MapBiomas legend codes and collection version must be checked before evaluation.",
                "Spatial/temporal independence and sampling design are not guaranteed by this pixel-level comparison.",
                "This evaluation does not establish causality or legal evidence of deforestation.",
            ],
        }


def evaluate_change_spatial_holdout(
    predicted_mask_path: str | Path,
    reference_before_path: str | Path,
    reference_after_path: str | Path,
    *,
    forest_class_codes: tuple[int, ...],
    block_size: int = 512,
    test_fraction: float = 0.25,
    random_state: int = 42,
    buffer_blocks: int = 1,
    bootstrap_repeats: int = 1000,
) -> dict[str, Any]:
    """Evaluate a frozen binary change mask on spatially held-out raster blocks.

    The prediction/threshold/model must be frozen before this function is run.
    Test blocks are selected deterministically; neighboring blocks within the
    optional Chebyshev buffer are excluded from the calibration region. Metrics
    and percentile confidence intervals are computed only on held-out blocks.
    This is a spatial holdout protocol, not a substitute for external scenes,
    field observations, or independent expert review.
    """
    paths = [Path(p) for p in (
        predicted_mask_path, reference_before_path, reference_after_path
    )]
    if not forest_class_codes or any(
        type(code) is not int or code < 0 or code > 255
        for code in forest_class_codes
    ):
        raise ValueError("Informe códigos inteiros e não negativos das classes de floresta.")
    if len(set(forest_class_codes)) != len(forest_class_codes):
        raise ValueError("Os códigos de floresta não podem se repetir.")
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32.")
    if (
        isinstance(test_fraction, bool)
        or not isinstance(test_fraction, (int, float))
        or not 0.1 <= float(test_fraction) <= 0.5
    ):
        raise ValueError("test_fraction deve estar entre 0.1 e 0.5.")
    if type(random_state) is not int or random_state < 0:
        raise ValueError("random_state deve ser um inteiro não negativo.")
    if type(buffer_blocks) is not int or buffer_blocks < 0:
        raise ValueError("buffer_blocks deve ser um inteiro não negativo.")
    if type(bootstrap_repeats) is not int or bootstrap_repeats < 100:
        raise ValueError("bootstrap_repeats deve ser >= 100.")

    with (
        rasterio.open(paths[0]) as pred,
        rasterio.open(paths[1]) as ref_before,
        rasterio.open(paths[2]) as ref_after,
    ):
        grid = lambda ds: (ds.width, ds.height, ds.crs, ds.transform)
        if grid(pred) != grid(ref_before) or grid(pred) != grid(ref_after):
            raise ValueError(
                "Predição e referências precisam ter dimensões, CRS e transform idênticos."
            )
        if pred.crs is None:
            raise ValueError("Os rasters precisam declarar CRS.")
        if pred.count != 1 or ref_before.count != 1 or ref_after.count != 1:
            raise ValueError("Predição e referências devem ter uma banda.")

        rows = (pred.height + block_size - 1) // block_size
        cols = (pred.width + block_size - 1) // block_size
        total_blocks = rows * cols
        test_count = max(2, int(np.ceil(total_blocks * float(test_fraction))))
        if total_blocks < 8 or test_count >= total_blocks:
            raise ValueError(
                "A avaliação espacial exige ao menos 8 blocos e blocos suficientes "
                "para teste e calibração."
            )

        rng = np.random.default_rng(random_state)
        selected = set(
            int(value) for value in rng.choice(total_blocks, size=test_count, replace=False)
        )
        test_coords = {(index // cols, index % cols) for index in selected}
        buffered_coords = set()
        for row, col in test_coords:
            for dr in range(-buffer_blocks, buffer_blocks + 1):
                for dc in range(-buffer_blocks, buffer_blocks + 1):
                    candidate = (row + dr, col + dc)
                    if 0 <= candidate[0] < rows and 0 <= candidate[1] < cols:
                        buffered_coords.add(candidate)
        calibration_coords = buffered_coords - test_coords
        calibration_count = total_blocks - len(buffered_coords)
        if calibration_count < 2:
            raise ValueError(
                "O buffer espacial deixou menos de dois blocos para calibração; "
                "aumente a área ou reduza block_size/buffer_blocks."
            )

        per_test_block = []
        ignored_total = 0
        for row_index, col_index in sorted(test_coords):
            row = row_index * block_size
            col = col_index * block_size
            window = Window(
                col, row,
                min(block_size, pred.width - col),
                min(block_size, pred.height - row),
            )
            p = pred.read(1, window=window, masked=True)
            b = ref_before.read(1, window=window, masked=True)
            a = ref_after.read(1, window=window, masked=True)
            pv, bv, av = p.filled(255), b.filled(0), a.filled(0)
            valid = (
                ~np.ma.getmaskarray(p)
                & ~np.ma.getmaskarray(b)
                & ~np.ma.getmaskarray(a)
                & np.isin(pv, (0, 1))
            )
            reference_change = (
                np.isin(bv, forest_class_codes)
                & ~np.isin(av, forest_class_codes)
            )
            predicted_change = pv == 1
            tp = int(np.count_nonzero(valid & predicted_change & reference_change))
            fp = int(np.count_nonzero(valid & predicted_change & ~reference_change))
            fn = int(np.count_nonzero(valid & ~predicted_change & reference_change))
            tn = int(np.count_nonzero(valid & ~predicted_change & ~reference_change))
            ignored = int(valid.size - np.count_nonzero(valid))
            ignored_total += ignored
            per_test_block.append({
                "row": row_index, "col": col_index,
                "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                "ignored": ignored,
            })

        def aggregate(blocks):
            return {
                key: int(sum(item[key] for item in blocks))
                for key in ("tp", "fp", "fn", "tn")
            }

        def calculate(counts):
            tp, fp, fn, tn = (
                counts["tp"], counts["fp"], counts["fn"], counts["tn"]
            )
            precision = tp / (tp + fp) if tp + fp else None
            recall = tp / (tp + fn) if tp + fn else None
            f1 = (
                2 * precision * recall / (precision + recall)
                if precision is not None and recall is not None
                and precision + recall else None
            )
            iou = tp / (tp + fp + fn) if tp + fp + fn else None
            total = tp + fp + fn + tn
            accuracy = (tp + tn) / total if total else None
            return {
                "precision": precision, "recall": recall, "f1": f1,
                "iou": iou, "overall_accuracy": accuracy,
            }

        test_counts = aggregate(per_test_block)
        metrics = calculate(test_counts)
        bootstrap_metrics = {key: [] for key in metrics}
        for _ in range(bootstrap_repeats):
            sampled_indices = rng.integers(0, len(per_test_block), size=len(per_test_block))
            sampled = [per_test_block[index] for index in sampled_indices]
            sample_metrics = calculate(aggregate(sampled))
            for key, value in sample_metrics.items():
                if value is not None and np.isfinite(value):
                    bootstrap_metrics[key].append(float(value))

        confidence_intervals = {}
        for key, values in bootstrap_metrics.items():
            confidence_intervals[key] = (
                {
                    "lower_95": float(np.percentile(values, 2.5)),
                    "upper_95": float(np.percentile(values, 97.5)),
                    "valid_bootstrap_replicates": len(values),
                }
                if values else None
            )

        evaluated = sum(test_counts.values())
        return {
            "schema_version": "1.0.0",
            "method": "spatial_block_holdout_with_block_bootstrap",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "prediction": {"file_name": paths[0].name, "sha256": _sha256(paths[0])},
            "reference_before": {"file_name": paths[1].name, "sha256": _sha256(paths[1])},
            "reference_after": {"file_name": paths[2].name, "sha256": _sha256(paths[2])},
            "forest_class_codes": list(forest_class_codes),
            "spatial_split": {
                "block_size_pixels": block_size,
                "grid_rows": rows, "grid_cols": cols,
                "total_blocks": total_blocks,
                "test_blocks": len(test_coords),
                "calibration_blocks_available": calibration_count,
                "buffer_excluded_blocks": len(buffered_coords - test_coords),
                "buffer_blocks": buffer_blocks,
                "test_fraction_requested": float(test_fraction),
                "random_state": random_state,
                "test_block_coordinates_row_col": [
                    {"row": row, "col": col}
                    for row, col in sorted(test_coords)
                ],
                "prediction_and_threshold_must_be_frozen_before_test": True,
            },
            "confusion_matrix": {
                "true_positive": test_counts["tp"],
                "false_positive": test_counts["fp"],
                "false_negative": test_counts["fn"],
                "true_negative": test_counts["tn"],
            },
            "metrics": metrics,
            "confidence_intervals_95_block_bootstrap": confidence_intervals,
            "evaluated_pixels": evaluated,
            "ignored_pixels": ignored_total,
            "bootstrap": {
                "method": "resample held-out spatial blocks with replacement",
                "repeats": bootstrap_repeats,
                "random_state": random_state,
            },
            "limitations": [
                "The function evaluates a frozen prediction; it does not train or tune thresholds.",
                "The caller must ensure reference interpretation is independent and spatially valid.",
                "Block bootstrap intervals do not correct systematic reference-label errors.",
                "A single scene and one reference product do not establish external generalization.",
                "MapBiomas transitions are a proxy and do not establish the exact date or cause of change.",
                "External scenes, field observations and expert review remain necessary.",
            ],
        }
