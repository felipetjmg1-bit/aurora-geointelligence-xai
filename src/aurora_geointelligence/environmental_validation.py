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
