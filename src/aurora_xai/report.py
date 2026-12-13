"""Traceable report assembly and stable content digest."""
from datetime import datetime, timezone
import json
import numpy as np
from .explainability import explain_classes
from .provenance import canonical_hash, sha256_file

def _summary(values):
    finite = np.asarray(values)[np.isfinite(values)]
    if finite.size == 0:
        return {"valid_pixels": 0, "mean": None, "std": None}
    return {"valid_pixels": int(finite.size), "mean": float(finite.mean()), "std": float(finite.std())}

def build_report(input_path, config, metadata, bands, indices, labels, model_info):
    classes = explain_classes(
        labels, {k: v.reshape(-1) for k, v in indices.items()},
        list(config.band_map), model_info["band_contribution_percent"]
    )
    cfg = json.loads(config.canonical_json())
    report = {
        "schema_version": "1.0.0",
        "project": "Aurora GeoIntelligence XAI",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scene": metadata,
        "configuration": cfg,
        "provenance": {
            "input_sha256": sha256_file(input_path),
            "configuration_sha256": canonical_hash(cfg),
        },
        "processing": {
            "indices": {name: _summary(values) for name, values in indices.items()},
            "clustering": model_info,
            "classes": classes,
            "pixel_count": int(labels.size),
        },
        "limitations": [
            "Clusters não supervisionados não são classes de cobertura do solo.",
            "Índices dependem de bandas corretamente mapeadas e reflectância comparável.",
            "Não substitui validação de campo ou referência independente.",
        ],
    }
    stable = {key: value for key, value in report.items() if key != "generated_at_utc"}
    report["provenance"]["report_content_sha256"] = canonical_hash(stable)
    return report
