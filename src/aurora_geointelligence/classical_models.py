"""Concrete, trainable CPU model adapter built on scikit-learn.

This is a supervised classical baseline, not a pretrained geospatial foundation
model. Training labels must come from an explicitly supplied, trusted reference
dataset. No data or weights are downloaded automatically.
"""
from __future__ import annotations

from typing import Sequence

import numpy as np
from sklearn.ensemble import RandomForestClassifier

from .foundation_models import ModelInput, ModelMetadata, register_adapter


class RandomForestSpectralAdapter:
    """A real, locally trained RandomForest backbone for labeled spectral pixels."""

    def __init__(
        self,
        *,
        sensor: str = "SENTINEL-2",
        bands: Sequence[str] = ("B02", "B03", "B04", "B08"),
        n_estimators: int = 200,
        random_state: int = 42,
        n_jobs: int = -1,
    ) -> None:
        if n_estimators < 10:
            raise ValueError("n_estimators deve ser >= 10.")
        normalized_bands = tuple(str(band).strip() for band in bands)
        if not normalized_bands or any(not band for band in normalized_bands):
            raise ValueError("Informe nomes de bandas não vazios.")
        self.metadata = ModelMetadata(
            adapter_id="sklearn/random-forest-spectral-v1",
            display_name="Aurora Spectral Random Forest",
            architecture="scikit-learn RandomForestClassifier",
            license="BSD-3-Clause (scikit-learn); training labels supplied by operator",
            supported_sensors=(sensor,),
            input_bands=normalized_bands,
            framework="scikit-learn (CPU)",
            notes=(
                "Supervised baseline trained locally from operator-provided labels; "
                "not pretrained and not a foundation model."
            ),
        )
        self._model = RandomForestClassifier(
            n_estimators=int(n_estimators),
            random_state=int(random_state),
            n_jobs=int(n_jobs),
            class_weight="balanced_subsample",
        )
        self._is_fitted = False

    def fit(self, features: np.ndarray, labels: np.ndarray) -> "RandomForestSpectralAdapter":
        """Fit from N x C finite features and N reference labels."""
        x = np.asarray(features, dtype=np.float32)
        y = np.asarray(labels)
        if x.ndim != 2 or x.shape[1] != len(self.metadata.input_bands):
            raise ValueError("features deve ter formato N x C compatível com as bandas.")
        if len(x) < 10 or y.ndim != 1 or len(y) != len(x):
            raise ValueError("Forneça ao menos 10 amostras e um rótulo por amostra.")
        if not np.isfinite(x).all():
            raise ValueError("features contém NaN ou infinito.")
        if len(np.unique(y)) < 2:
            raise ValueError("O treino exige pelo menos duas classes de referência.")
        self._model.fit(x, y)
        self._is_fitted = True
        return self

    def predict(self, scene: ModelInput) -> np.ndarray:
        """Predict one class label per pixel, preserving the input H x W grid."""
        if not self._is_fitted:
            raise RuntimeError("O adaptador ainda não foi treinado com rótulos de referência.")
        array = scene.validate(self.metadata)
        height, width, channels = array.shape
        predicted = self._model.predict(array.reshape(-1, channels))
        return predicted.reshape(height, width)


def register_random_forest_adapter(adapter: RandomForestSpectralAdapter | None = None):
    """Explicitly register a trained adapter; importing this module has no side effects."""
    instance = adapter or RandomForestSpectralAdapter()
    register_adapter(instance)
    return instance
