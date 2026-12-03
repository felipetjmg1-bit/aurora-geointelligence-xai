"""Metrics for comparing unsupervised cluster maps with reference labels.

Cluster IDs are arbitrary. This module performs an optimal one-to-one
post-hoc assignment for evaluation only; it does not turn the clustering
model into a semantic classifier or provide an independent validation split.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import linear_sum_assignment


def _json_scalar(value):
    return value.item() if isinstance(value, np.generic) else value


def evaluate_cluster_map(
    predicted: np.ndarray,
    reference: np.ndarray,
    *,
    ignore_label=None,
) -> dict:
    """Evaluate a cluster raster against an aligned reference-label raster.

    Both arrays must have the same 2-D shape and pixel alignment. A Hungarian
    assignment maximizes agreement between arbitrary cluster IDs and reference
    classes. The mapping is estimated on the supplied evaluation pixels, so
    scores are descriptive agreement metrics, not an unbiased test estimate.
    """
    predicted = np.asarray(predicted)
    reference = np.asarray(reference)
    if predicted.ndim != 2 or reference.ndim != 2:
        raise ValueError("As matrizes prevista e de referência devem ser 2D.")
    if predicted.shape != reference.shape:
        raise ValueError("As matrizes devem ter a mesma dimensão e alinhamento.")
    if predicted.size == 0:
        raise ValueError("As matrizes não podem estar vazias.")

    valid = np.ones(reference.shape, dtype=bool)
    for values in (predicted, reference):
        if np.issubdtype(values.dtype, np.number):
            valid &= np.isfinite(values)
        else:
            valid &= values != None  # noqa: E711
    if ignore_label is not None:
        valid &= reference != ignore_label

    pred = predicted[valid].reshape(-1)
    ref = reference[valid].reshape(-1)
    if pred.size == 0:
        raise ValueError("Não há pixels válidos para avaliação.")

    pred_labels = np.unique(pred)
    ref_labels = np.unique(ref)
    contingency = np.zeros((len(ref_labels), len(pred_labels)), dtype=np.int64)
    ref_lookup = {value: index for index, value in enumerate(ref_labels)}
    pred_lookup = {value: index for index, value in enumerate(pred_labels)}
    for p, r in zip(pred, ref):
        contingency[ref_lookup[r], pred_lookup[p]] += 1

    row_ind, col_ind = linear_sum_assignment(-contingency)
    mapping = {
        _json_scalar(pred_labels[col]): _json_scalar(ref_labels[row])
        for row, col in zip(row_ind, col_ind)
    }
    matched = np.zeros(len(ref_labels), dtype=np.int64)
    for row, col in zip(row_ind, col_ind):
        matched[row] = contingency[row, col]

    per_class = []
    ious, f1s = [], []
    total = int(pred.size)
    for index, label in enumerate(ref_labels):
        tp = int(matched[index])
        support = int(contingency[index].sum())
        predicted_as_class = sum(
            int(contingency[row, col])
            for row, col in zip(row_ind, col_ind)
            if row == index
        )
        # Under a one-to-one mapping, only the assigned cluster predicts this
        # class. All other clusters mapped elsewhere count as false negatives
        # for this reference class, while mapped clusters from other classes
        # contribute false positives through their assigned prediction column.
        assigned_col = next((int(col) for row, col in zip(row_ind, col_ind) if row == index), None)
        fp = int(contingency[:, assigned_col].sum() - tp) if assigned_col is not None else 0
        fn = support - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        union = tp + fp + fn
        iou = tp / union if union else 0.0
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
        "valid_pixels": total,
        "ignored_pixels": int(predicted.size - total),
        "reference_class_count": int(len(ref_labels)),
        "predicted_cluster_count": int(len(pred_labels)),
        "matched_pixels": matched_pixels,
        "unmatched_cluster_pixels": total - matched_pixels,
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
