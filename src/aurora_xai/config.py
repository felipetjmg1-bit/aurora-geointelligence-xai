"""Validated deterministic analysis configuration."""

from dataclasses import asdict, dataclass
import json


@dataclass(frozen=True)
class AnalysisConfig:
    band_map: dict
    clusters: int = 5
    random_state: int = 42
    max_pixels: int = 4_000_000

    def validate(self):
        if not 2 <= self.clusters <= 8:
            raise ValueError("clusters deve estar entre 2 e 8.")
        if self.max_pixels < 1:
            raise ValueError("max_pixels deve ser positivo.")
        required = {"red", "green", "nir", "swir1", "swir2"}
        if required.difference(self.band_map):
            raise ValueError(
                "band_map requer red, green, nir, swir1 e swir2."
            )
        if any(int(value) < 1 for value in self.band_map.values()):
            raise ValueError("Índices de banda são 1-based.")
        return self

    def canonical_json(self):
        return json.dumps(
            asdict(self),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
