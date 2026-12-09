"""Optional pretrained-model engines for Aurora GeoIntelligence XAI.

The MiniBatchKMeans baseline remains the default and the honest fallback.
Engines are opt-in: torch is not a required dependency, weights are downloaded
on first use with a pinned checksum, and failures degrade to the baseline
instead of blocking analysis.

Embeddings and activation maps are exploratory features on the display-stretched
preview. They are not land-cover classification, not calibrated reflectance and
not model explainability (no attention, no Grad-CAM, no causal claim).
"""
from __future__ import annotations

import hashlib
import os
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

MODEL_INPUT_SIZE = 224
WEIGHTS_REGISTRY = {
    "sentinel2-rgb-moco": {
        "display_name": "ResNet18 MoCo — SSL4EO-S12 (Sentinel-2 RGB)",
        "url": "https://huggingface.co/torchgeo/resnet18_sentinel2_rgb_moco/resolve/main/resnet18_sentinel2_rgb_moco.pth",
        "sha256": "e3a335e38d1d189ad3b0eba4be4004a9c52c5e846317b6737ac9f0fac57e1ac8",
        "license": "CC-BY-4.0",
        "source": "zhu-xlab/SSL4EO-S12, redistribuído via torchgeo",
        "publication": "https://arxiv.org/abs/2211.07044",
        "embedding_dim": 512,
        "size_mb": 45,
    },
}
DOWNLOAD_TIMEOUT_SECONDS = 120


@dataclass
class EngineInfo:
    key: str
    name: str
    license: str
    source: str
    publication: str
    embedding_dim: int
    weights_file: str


def torch_available() -> bool:
    try:
        import torch  # noqa: F401

        return True
    except ImportError:
        return False


def _cache_dir() -> Path:
    override = os.environ.get("AURORA_MODEL_CACHE")
    base = Path(override) if override else Path(tempfile.gettempdir()) / "aurora-models"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _verified_weight_bytes(key: str) -> bytes:
    entry = WEIGHTS_REGISTRY[key]
    target = _cache_dir() / f"{key}.pth"
    data = target.read_bytes() if target.exists() else None
    if data is None:
        tmp = target.with_suffix(".download")
        with urllib.request.urlopen(entry["url"], timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:
            data = response.read()
        tmp.write_bytes(data)
        tmp.replace(target)
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        target.unlink(missing_ok=True)
        raise ValueError("Checksum dos pesos não confere; arquivo recusado e removido.")
    return data


def _stretch_channel(array: np.ndarray) -> np.ndarray:
    low, high = np.percentile(array, [2, 98])
    if high <= low:
        return np.zeros(array.shape, dtype=np.float32)
    return np.clip((array - low) / (high - low), 0, 1).astype(np.float32)


class TorchEmbeddingEngine:
    """ResNet18 backbone producing scene embeddings and a coarse activation map.

    The activation map is the channel mean of the last convolutional block
    upsampled to the preview size. It is a visualization of where generic
    features fire, not an explanation of a decision.
    """

    def __init__(self, model, torch, info: EngineInfo):
        self._model = model.eval()
        self._torch = torch
        self.info = info
        self._activation: np.ndarray | None = None

        def _hook(_module, _inputs, output):
            self._activation = output.detach().cpu().numpy()[0]

        handle_source = getattr(model, "layer4", None)
        if handle_source is not None:
            handle_source.register_forward_hook(_hook)

    @classmethod
    def from_model(cls, model, torch, key: str = "sentinel2-rgb-moco", weights_file: str = "<memory>") -> "TorchEmbeddingEngine":
        entry = WEIGHTS_REGISTRY[key]
        info = EngineInfo(key, entry["display_name"], entry["license"], entry["source"], entry["publication"], entry["embedding_dim"], weights_file)
        return cls(model, torch, info)

    @classmethod
    def from_registry(cls, key: str = "sentinel2-rgb-moco") -> "TorchEmbeddingEngine":
        if not torch_available():
            raise RuntimeError("Motor de embeddings indisponível: instale o extra 'model' (torch + torchvision).")
        import torch
        from torchvision import models

        import io

        data = _verified_weight_bytes(key)
        state = torch.load(io.BytesIO(data), map_location="cpu", weights_only=True)
        if isinstance(state, dict) and "state_dict" in state:
            state = state["state_dict"]
        cleaned = {k[len("module."):] if k.startswith("module.") else k: v for k, v in state.items()}
        model = models.resnet18(weights=None)
        model.load_state_dict(cleaned, strict=False)
        model.fc = torch.nn.Identity()
        return cls.from_model(model, torch, key, str(_cache_dir() / f"{key}.pth"))

    def _to_tensor(self, image: Image.Image):
        torch = self._torch
        rgb_image = image.convert("RGB")
        width, height = rgb_image.size
        scale = 256 / min(width, height)
        resized = rgb_image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.BILINEAR)
        left = (resized.width - MODEL_INPUT_SIZE) // 2
        top = (resized.height - MODEL_INPUT_SIZE) // 2
        cropped = resized.crop((left, top, left + MODEL_INPUT_SIZE, top + MODEL_INPUT_SIZE))
        rgb = np.asarray(cropped, dtype=np.float32) / 255.0
        return torch.from_numpy(np.moveaxis(rgb, -1, 0)).unsqueeze(0)

    def embed(self, image: Image.Image) -> np.ndarray:
        with self._torch.no_grad():
            vector = self._model(self._to_tensor(image))
        return vector.detach().cpu().numpy().reshape(-1).astype(np.float32)

    def activation_map(self, image: Image.Image, size: tuple[int, int]) -> Image.Image:
        self.embed(image)
        if self._activation is None:
            raise RuntimeError("O backbone não expôs mapa de ativação.")
        channel_mean = self._activation.mean(axis=0)
        heat = _stretch_channel(channel_mean)
        scaled = (heat * 255).astype(np.uint8)
        ramp = np.stack([scaled, np.minimum(255, 2 * np.abs(scaled.astype(np.int16) - 127)).astype(np.uint8), 255 - scaled], axis=-1)
        return Image.fromarray(ramp).resize(size, Image.Resampling.BILINEAR)

    def describe(self) -> dict:
        return {
            "engine": self.info.name,
            "weights_file": self.info.weights_file,
            "license": self.info.license,
            "source": self.info.source,
            "publication": self.info.publication,
            "input": "preview RGB reamostrado para 224×224, escala 0–1",
            "outputs": ["embedding de cena (512-d)", "mapa médio de ativação do último bloco convolucional"],
            "caveat": "Features genéricas sobre o preview com stretch de exibição; não são classificação de cobertura do solo, refletância calibrada nem explicação de decisão.",
        }
