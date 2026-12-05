"""Spatially separated supervised baseline and model-faithful feature diagnostics."""
from __future__ import annotations
from typing import Any
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GroupShuffleSplit

def _json_value(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    return value

def evaluate_spatial_classifier(features, labels, spatial_groups, *, test_size=0.2,
                                random_state=42, n_estimators=200, n_repeats=5) -> dict:
    """Train/evaluate a CPU RandomForest with disjoint caller-defined spatial blocks."""
    x = np.asarray(features, dtype=np.float32)
    y = np.asarray(labels)
    groups = np.asarray(spatial_groups)
    if x.ndim != 2 or x.shape[0] < 10 or x.shape[1] < 1:
        raise ValueError("features deve ser uma matriz 2D com pelo menos 10 amostras.")
    if y.ndim != 1 or groups.ndim != 1 or len(y) != len(x) or len(groups) != len(x):
        raise ValueError("labels e spatial_groups devem ter uma entrada por linha de features.")
    if not np.isfinite(x).all():
        raise ValueError("features contém NaN ou infinito; trate nodata antes da avaliação.")
    if len(np.unique(y)) < 2:
        raise ValueError("São necessárias pelo menos duas classes de referência.")
    if len(np.unique(groups)) < 3:
        raise ValueError("São necessários pelo menos três blocos espaciais independentes.")
    if not 0.1 <= float(test_size) <= 0.5:
        raise ValueError("test_size deve estar entre 0.1 e 0.5.")
    if n_estimators < 10 or n_repeats < 1:
        raise ValueError("n_estimators deve ser >= 10 e n_repeats >= 1.")
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    train_idx, test_idx = next(splitter.split(x, y, groups))
    train_classes, test_classes = np.unique(y[train_idx]), np.unique(y[test_idx])
    if len(train_classes) < 2:
        raise ValueError("A partição de treino contém menos de duas classes.")
    if not set(test_classes.tolist()).issubset(set(train_classes.tolist())):
        raise ValueError("O teste contém classe ausente no treino; revise os blocos espaciais.")
    model = RandomForestClassifier(n_estimators=int(n_estimators), random_state=int(random_state),
                                   n_jobs=-1, class_weight="balanced_subsample")
    model.fit(x[train_idx], y[train_idx])
    predicted = model.predict(x[test_idx])
    classes = model.classes_
    baseline_f1 = f1_score(y[test_idx], predicted, average="macro", zero_division=0)
    rng = np.random.default_rng(random_state)
    permutation = []
    for feature_index in range(x.shape[1]):
        drops = []
        for _ in range(n_repeats):
            perturbed = x[test_idx].copy()
            perturbed[:, feature_index] = perturbed[rng.permutation(len(perturbed)), feature_index]
            score = f1_score(y[test_idx], model.predict(perturbed), average="macro", zero_division=0)
            drops.append(float(baseline_f1 - score))
        permutation.append({"feature_index_0_based": feature_index,
                            "macro_f1_drop_mean": float(np.mean(drops)),
                            "macro_f1_drop_std": float(np.std(drops)),
                            "interpretation": "Impacto preditivo por permutação; não é explicação causal."})
    train_groups, test_groups = set(groups[train_idx].tolist()), set(groups[test_idx].tolist())
    return {
        "schema_version": "1.0.0",
        "model": "scikit-learn RandomForestClassifier",
        "execution": {"device": "CPU", "random_state": int(random_state), "n_estimators": int(n_estimators)},
        "split": {"method": "GroupShuffleSplit", "unit": "caller_supplied_spatial_block",
                  "train_samples": int(len(train_idx)), "test_samples": int(len(test_idx)),
                  "train_spatial_groups": int(len(train_groups)), "test_spatial_groups": int(len(test_groups)),
                  "spatial_group_overlap": bool(train_groups.intersection(test_groups))},
        "metrics": {"accuracy": float(accuracy_score(y[test_idx], predicted)),
                    "macro_f1": float(baseline_f1),
                    "confusion_matrix": confusion_matrix(y[test_idx], predicted, labels=classes).tolist(),
                    "class_labels": [_json_value(v) for v in classes],
                    "classification_report": classification_report(y[test_idx], predicted, labels=classes,
                                                                     output_dict=True, zero_division=0)},
        "permutation_diagnostics": {"metric": "macro_f1", "repeats": int(n_repeats),
            "baseline_macro_f1": float(baseline_f1), "features": permutation,
            "fidelity_note": "Perturbation sensitivity measures dependence of this fitted model's predictions on each feature. It is not causal attribution and must be interpreted with correlated spectral bands and sampling design."},
        "limitations": ["Requires trusted reference labels and meaningful spatial block IDs.",
            "Spatial holdout reduces neighboring-sample leakage but does not replace external validation.",
            "RandomForest is a supervised baseline, not a pretrained Earth observation foundation model.",
            "Feature permutation can underestimate importance when predictors are correlated."]
    }
