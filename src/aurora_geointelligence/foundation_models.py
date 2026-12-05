"""Optional, offline-first contract for geospatial foundation-model adapters.

No model framework, checkpoint, network client, or pretrained model is imported here.
Concrete adapters are supplied by optional integrations and registered explicitly.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np


@dataclass(frozen=True)
class ModelMetadata:
    adapter_id: str
    display_name: str
    architecture: str
    license: str
    supported_sensors: tuple[str, ...]
    input_bands: tuple[str, ...]
    framework: str = "optional"
    weights_path: str | None = None
    weights_sha256: str | None = None
    minimum_ram_gb: float | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.adapter_id.strip():
            raise ValueError("adapter_id não pode ser vazio.")
        if not self.display_name.strip() or not self.architecture.strip():
            raise ValueError("display_name e architecture são obrigatórios.")
        if not self.license.strip():
            raise ValueError("A licença do modelo deve ser declarada.")
        if not self.supported_sensors or not self.input_bands:
            raise ValueError("Declare sensores e bandas de entrada suportados.")
        if len(set(self.input_bands)) != len(self.input_bands):
            raise ValueError("input_bands não pode conter nomes duplicados.")
        if self.weights_sha256 and (
            len(self.weights_sha256) != 64
            or any(c not in "0123456789abcdefABCDEF" for c in self.weights_sha256)
        ):
            raise ValueError("weights_sha256 deve ser um SHA-256 hexadecimal de 64 caracteres.")
        if self.minimum_ram_gb is not None and self.minimum_ram_gb <= 0:
            raise ValueError("minimum_ram_gb deve ser positivo.")


@dataclass(frozen=True)
class ModelInput:
    """A single scene/tile in H x W x C order, with explicit sensor and band order."""
    data: np.ndarray
    sensor: str
    band_names: tuple[str, ...]

    def validate(self, metadata: ModelMetadata) -> np.ndarray:
        array = np.asarray(self.data)
        if array.ndim != 3 or min(array.shape) < 1:
            raise ValueError("Entrada deve ter formato H x W x C, com dimensões positivas.")
        if array.shape[2] != len(self.band_names):
            raise ValueError("Quantidade de bandas não corresponde a band_names.")
        if self.sensor not in metadata.supported_sensors:
            raise ValueError(f"Sensor não suportado pelo adaptador: {self.sensor}.")
        if tuple(self.band_names) != tuple(metadata.input_bands):
            raise ValueError("Ordem/nomes das bandas não correspondem ao contrato do modelo.")
        if not np.issubdtype(array.dtype, np.number) or not np.isfinite(array).all():
            raise ValueError("Entrada deve conter apenas valores numéricos finitos.")
        return array.astype(np.float32, copy=False)


@runtime_checkable
class FoundationModelAdapter(Protocol):
    """Contract implemented by optional, concrete model integrations."""
    @property
    def metadata(self) -> ModelMetadata: ...

    def predict(self, scene: ModelInput) -> np.ndarray:
        """Return a documented H x W output or H x W x K score tensor."""
        ...


_ADAPTERS: dict[str, FoundationModelAdapter] = {}


def register_adapter(adapter: FoundationModelAdapter, *, replace: bool = False) -> None:
    metadata = adapter.metadata
    if not isinstance(metadata, ModelMetadata):
        raise TypeError("adapter.metadata deve ser ModelMetadata.")
    if metadata.adapter_id in _ADAPTERS and not replace:
        raise ValueError(f"Já existe um adaptador registrado: {metadata.adapter_id}.")
    _ADAPTERS[metadata.adapter_id] = adapter


def unregister_adapter(adapter_id: str) -> None:
    _ADAPTERS.pop(adapter_id, None)


def get_adapter(adapter_id: str) -> FoundationModelAdapter:
    try:
        return _ADAPTERS[adapter_id]
    except KeyError as exc:
        raise LookupError(
            f"Adaptador '{adapter_id}' indisponível. Instale/registre uma integração opcional."
        ) from exc


def list_adapters() -> list[dict[str, str]]:
    """Return descriptive metadata only; never loads weights or downloads files."""
    return [
        {
            "adapter_id": item.metadata.adapter_id,
            "display_name": item.metadata.display_name,
            "architecture": item.metadata.architecture,
            "license": item.metadata.license,
            "framework": item.metadata.framework,
        }
        for item in sorted(_ADAPTERS.values(), key=lambda value: value.metadata.adapter_id)
    ]


def verify_weights(metadata: ModelMetadata) -> dict[str, str | bool]:
    """Verify an explicitly configured local checkpoint; never fetch remote weights."""
    if not metadata.weights_path:
        raise ValueError("weights_path local não foi configurado.")
    if not metadata.weights_sha256:
        raise ValueError("weights_sha256 esperado deve ser declarado antes de carregar pesos.")
    path = Path(metadata.weights_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Checkpoint local não encontrado: {path}")
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    expected = metadata.weights_sha256.lower()
    if actual != expected:
        raise ValueError("SHA-256 do checkpoint não confere com o manifesto.")
    return {"verified": True, "sha256": actual, "path": str(path.resolve())}


def run_adapter(adapter_id: str, scene: ModelInput) -> np.ndarray:
    """Validate the input contract, then invoke an already registered adapter."""
    adapter = get_adapter(adapter_id)
    array = scene.validate(adapter.metadata)
    output = np.asarray(adapter.predict(ModelInput(array, scene.sensor, scene.band_names)))
    if output.ndim not in (2, 3) or output.shape[:2] != array.shape[:2]:
        raise ValueError("Saída do adaptador deve preservar H x W (com K opcional).")
    if not np.issubdtype(output.dtype, np.number) or not np.isfinite(output).all():
        raise ValueError("Saída do adaptador contém valores não numéricos ou não finitos.")
    return output
