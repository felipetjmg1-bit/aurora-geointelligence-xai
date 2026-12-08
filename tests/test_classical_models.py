from __future__ import annotations

import numpy as np
import pytest

from aurora_geointelligence.classical_models import RandomForestSpectralAdapter
from aurora_geointelligence.foundation_models import ModelInput


def test_random_forest_adapter_requires_reference_training():
    adapter = RandomForestSpectralAdapter(n_estimators=20)
    scene = ModelInput(
        np.ones((4, 5, 4), dtype=np.float32),
        "SENTINEL-2",
        ("B02", "B03", "B04", "B08"),
    )
    with pytest.raises(RuntimeError, match="não foi treinado"):
        adapter.predict(scene)


def test_random_forest_adapter_fits_and_preserves_spatial_shape():
    rng = np.random.default_rng(7)
    features = rng.normal(size=(80, 4)).astype(np.float32)
    labels = (features[:, 0] > 0).astype(np.uint8)
    adapter = RandomForestSpectralAdapter(n_estimators=20).fit(features, labels)
    scene_data = rng.normal(size=(6, 7, 4)).astype(np.float32)
    output = adapter.predict(
        ModelInput(scene_data, "SENTINEL-2", ("B02", "B03", "B04", "B08"))
    )
    assert output.shape == (6, 7)
    assert set(np.unique(output)).issubset({0, 1})


def test_random_forest_adapter_rejects_invalid_training_data():
    adapter = RandomForestSpectralAdapter(n_estimators=20)
    with pytest.raises(ValueError, match="duas classes"):
        adapter.fit(np.ones((12, 4)), np.ones(12))
    with pytest.raises(ValueError, match="NaN"):
        bad = np.ones((12, 4))
        bad[0, 0] = np.nan
        adapter.fit(bad, np.arange(12) % 2)
