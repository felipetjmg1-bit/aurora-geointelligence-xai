"""Metrics for comparing unsupervised cluster maps with reference labels."""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment


def _json_scalar(value):
    return value.item() if isinstance(value, np.generic) else value


def _valid_label_mask(values: np.ndarray) -> np.ndarray:
    """Return a mask excluding null and non-finite labels, including object arrays."""
    if np.issubdtype(values.dtype, np.number):
        return np.isfinite(values)
    if values.dtype.kind == "O":
        valid = np.ones(values.shape, dtype=bool)
        for index, value in enumerate(values.flat):
            if value is None:
                valid.flat[index] = False
                continue
            try:
                finite = np.isfinite(value)
            except (TypeError, ValueError):
                continue
            if isinstance(finite, (bool, np.bool_)) and not finite:
                valid.flat[index] = False
        return valid
    return values != None  # noqa: E711


def _summarize_contingency(contingency, ref_labels, pred_labels, total, ignored):
    row_ind, col_ind = linear_sum_assignment(-contingency)
    mapping = {
        _json_scalar(pred_labels[col]): _json_scalar(ref_labels[row])
        for row, col in zip(row_ind, col_ind)
    }
    matched = np.zeros(len(ref_labels), dtype=np.int64)
    for row, col in zip(row_ind, col_ind):
        matched[row] = contingency[row, col]

    per_class, ious, f1s = [], [], []
    for index, label in enumerate(ref_labels):
        tp = int(matched[index])
        support = int(contingency[index].sum())
        assigned_col = next((int(col) for row, col in zip(row_ind, col_ind) if row == index), None)
        fp = int(contingency[:, assigned_col].sum() - tp) if assigned_col is not None else 0
        fn = support - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
        ious.append(iou)
        f1s.append(f1)
        per_class.append({
            "reference_label": _json_scalar(label),
            "support": support,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": round(precision, 6),
            "recall": round(recall, 6),
            "f1": round(f1, 6),
            "iou": round(iou, 6),
        })

    matched_pixels = int(matched.sum())
    return {
        "method": "hungarian_optimal_one_to_one_cluster_to_reference_assignment",
        "mapping_predicted_cluster_to_reference_label": [
            {"cluster": _json_scalar(cluster), "reference_label": mapping.get(_json_scalar(cluster))}
            for cluster in pred_labels
        ],
        "valid_pixels": int(total),
        "ignored_pixels": int(ignored),
        "reference_class_count": int(len(ref_labels)),
        "predicted_cluster_count": int(len(pred_labels)),
        "matched_pixels": matched_pixels,
        "unmatched_cluster_pixels": int(total - matched_pixels),
        "overall_accuracy_after_assignment": round(matched_pixels / total, 6),
        "macro_f1": round(float(np.mean(f1s)), 6),
        "macro_iou": round(float(np.mean(ious)), 6),
        "per_class": per_class,
        "confusion_matrix": {
            "rows_reference_labels": [_json_scalar(value) for value in ref_labels],
            "columns_predicted_clusters": [_json_scalar(value) for value in pred_labels],
            "values": contingency.tolist(),
        },
        "caveat": (
            "A atribuição ótima é ajustada nos próprios pixels avaliados. "
            "As métricas são descritivas e não substituem validação independente "
            "com separação espacial/temporal e protocolo de amostragem."
        ),
    }


def evaluate_cluster_map(
    predicted: np.ndarray,
    reference: np.ndarray,
    *,
    ignore_label=None,
) -> dict:
    """Compare 2-D aligned arrays; cluster IDs are matched optimally to classes."""
    predicted = np.asarray(predicted)
    reference = np.asarray(reference)
    if predicted.ndim != 2 or reference.ndim != 2:
        raise ValueError("As matrizes prevista e de referência devem ser 2D.")
    if predicted.shape != reference.shape:
        raise ValueError("As matrizes devem ter a mesma dimensão e alinhamento.")
    if predicted.size == 0:
        raise ValueError("As matrizes não podem estar vazias.")

    valid = _valid_label_mask(predicted) & _valid_label_mask(reference)
    if ignore_label is not None:
        valid &= reference != ignore_label

    pred = predicted[valid].reshape(-1)
    ref = reference[valid].reshape(-1)
    if pred.size == 0:
        raise ValueError("Não há pixels válidos para avaliação.")

    ref_labels, ref_inverse = np.unique(ref, return_inverse=True)
    pred_labels, pred_inverse = np.unique(pred, return_inverse=True)
    contingency = np.zeros((len(ref_labels), len(pred_labels)), dtype=np.int64)
    np.add.at(contingency, (ref_inverse, pred_inverse), 1)
    return _summarize_contingency(
        contingency, ref_labels, pred_labels, pred.size, predicted.size - pred.size
    )


def evaluate_cluster_rasters(
    predicted_path: str,
    reference_path: str,
    *,
    ignore_label=None,
) -> dict:
    """Compare two single-band GeoTIFFs window-by-window without loading full rasters."""
    import rasterio

    pair_counts: dict[tuple[object, object], int] = {}
    valid_total = 0
    ignored_total = 0
    with rasterio.open(predicted_path) as predicted, rasterio.open(reference_path) as reference:
        if predicted.count != 1 or reference.count != 1:
            raise ValueError("Os GeoTIFFs previstos e de referência devem conter exatamente uma banda.")
        if (predicted.width, predicted.height) != (reference.width, reference.height):
            raise ValueError("Os GeoTIFFs devem ter a mesma dimensão.")
        if predicted.crs != reference.crs or predicted.transform != reference.transform:
            raise ValueError("CRS ou transformação afim diferentes: rasters não estão alinhados.")
        for _, window in predicted.block_windows(1):
            p = predicted.read(1, window=window, masked=True)
            r = reference.read(1, window=window, masked=True)
            p_values = np.asarray(p.data)
            r_values = np.asarray(r.data)
            valid = ~(np.ma.getmaskarray(p) | np.ma.getmaskarray(r))
            if np.issubdtype(p_values.dtype, np.number):
                valid &= np.isfinite(p_values)
            if np.issubdtype(r_values.dtype, np.number):
                valid &= np.isfinite(r_values)
            if ignore_label is not None:
                valid &= r_values != ignore_label
            p_valid = p_values[valid]
            r_valid = r_values[valid]
            ignored_total += int(valid.size - valid.sum())
            if not valid.any():
                continue
            pairs, counts = np.unique(
                np.column_stack((r_valid, p_valid)), axis=0, return_counts=True
            )
            for pair, count in zip(pairs, counts):
                key = (_json_scalar(pair[0]), _json_scalar(pair[1]))
                pair_counts[key] = pair_counts.get(key, 0) + int(count)
            valid_total += int(valid.sum())

    if valid_total == 0:
        raise ValueError("Não há pixels válidos para avaliação.")
    ref_labels = np.unique([key[0] for key in pair_counts])
    pred_labels = np.unique([key[1] for key in pair_counts])
    ref_lookup = {value: index for index, value in enumerate(ref_labels)}
    pred_lookup = {value: index for index, value in enumerate(pred_labels)}
    contingency = np.zeros((len(ref_labels), len(pred_labels)), dtype=np.int64)
    for (ref_label, pred_label), count in pair_counts.items():
        contingency[ref_lookup[ref_label], pred_lookup[pred_label]] = count

    result = _summarize_contingency(
        contingency, ref_labels, pred_labels, valid_total, ignored_total
    )
    result["evaluation_mode"] = "windowed_geotiff"
    result["grid_validation"] = "same_dimensions_crs_and_affine_transform"
    result["predicted_raster"] = str(predicted_path)
    result["reference_raster"] = str(reference_path)
    return result
