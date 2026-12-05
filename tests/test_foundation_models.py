from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

from aurora_geointelligence.foundation_models import (
    ModelInput, ModelMetadata, get_adapter, list_adapters, register_adapter,
    run_adapter, unregister_adapter, verify_weights,
)


class TinyAdapter:
    metadata = ModelMetadata(
        adapter_id="test/tiny",
        display_name="Tiny test adapter",
        architecture="identity-test",
        license="test-only",
        supported_sensors=("SYNTHETIC",),
        input_bands=("red", "nir"),
    )

    def predict(self, scene):
        return scene.data.mean(axis=2)


@pytest.fixture(autouse=True)
def clean_registry():
    unregister_adapter("test/tiny")
    yield
    unregister_adapter("test/tiny")


def test_registry_is_explicit_and_no_builtin_weights_are_loaded():
    assert all(item["adapter_id"] != "test/tiny" for item in list_adapters())
    with pytest.raises(LookupError, match="indisponível"):
        get_adapter("test/tiny")
    register_adapter(TinyAdapter())
    assert list_adapters()[0]["adapter_id"] == "test/tiny"


def test_adapter_validates_sensor_band_order_and_output_shape():
    register_adapter(TinyAdapter())
    scene = ModelInput(np.ones((8, 9, 2), dtype=np.float32), "SYNTHETIC", ("red", "nir"))
    output = run_adapter("test/tiny", scene)
    assert output.shape == (8, 9)
    with pytest.raises(ValueError, match="Sensor não suportado"):
        run_adapter("test/tiny", ModelInput(scene.data, "UNKNOWN", scene.band_names))
    with pytest.raises(ValueError, match="Ordem/nomes"):
        run_adapter("test/tiny", ModelInput(scene.data, "SYNTHETIC", ("nir", "red")))


def test_model_metadata_requires_license_and_unique_bands():
    with pytest.raises(ValueError, match="licença"):
        ModelMetadata("x", "X", "arch", "", ("S",), ("red",))
    with pytest.raises(ValueError, match="duplicados"):
        ModelMetadata("x", "X", "arch", "MIT", ("S",), ("red", "red"))


def test_local_checkpoint_hash_is_verified(tmp_path: Path):
    checkpoint = tmp_path / "weights.bin"
    checkpoint.write_bytes(b"synthetic-checkpoint")
    digest = sha256(checkpoint.read_bytes()).hexdigest()
    metadata = ModelMetadata(
        "local/test", "Local test", "test-arch", "test-only", ("SYNTHETIC",),
        ("red",), weights_path=str(checkpoint), weights_sha256=digest,
    )
    assert verify_weights(metadata)["verified"] is True
    bad = ModelMetadata(
        "local/bad", "Local bad", "test-arch", "test-only", ("SYNTHETIC",),
        ("red",), weights_path=str(checkpoint), weights_sha256="0" * 64,
    )
    with pytest.raises(ValueError, match="não confere"):
        verify_weights(bad)


def test_input_rejects_nonfinite_values():
    metadata = TinyAdapter.metadata
    bad = np.ones((2, 2, 2), dtype=np.float32)
    bad[0, 0, 0] = np.nan
    with pytest.raises(ValueError, match="finitos"):
        ModelInput(bad, "SYNTHETIC", ("red", "nir")).validate(metadata)
