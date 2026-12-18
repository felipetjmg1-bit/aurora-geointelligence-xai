# Aurora Orbital X-37: edge inference module

## Scope
The Orbital X-37 software path is an edge-oriented component inside Aurora GeoIntelligence XAI.
It provides deterministic CPU processing, RGB/multiband ingestion, cloud-like scene triage,
scene-relative spectral anomaly screening, portable XAI maps and a compact integrity-checked
alert package.

## Execute
```bash
PYTHONPATH=src python -m aurora_geointelligence.orbital_edge_pipeline --output outputs/orbital-edge
PYTHONPATH=src python -m aurora_geointelligence.orbital_edge_pipeline --input data/scene.tif --bands 1,2,3,4,5 --output outputs/scene
pytest -q tests/test_orbital_edge_pipeline.py
```

GeoTIFF input requires Rasterio, already present in the project's geospatial dependency profile.
NPY input uses HxW or HxWxBands arrays. Band indexes are 1-based and should be documented in the
scene manifest. Omit --input for the deterministic synthetic software fixture.

## Evidence and interpretation
The cloud score is a visible-band brightness/saturation heuristic. The anomaly score measures
deviation from the current scene's robust per-band baseline. Neither is a validated cloud product,
thermal detector, deforestation classifier or causal model. A thermal claim requires an identified
thermal band, sensor calibration, radiometric workflow and independent labels.

The alert's source hash covers the exact source file bytes. For synthetic input it covers a
canonical descriptor and array hash. The payload hash covers canonical compact JSON with
payload_sha256 set to null before hashing. Recompute this convention to verify integrity.

## Edge and orbital qualification boundary
This module has not been qualified on flight hardware or in orbit. It has no measured power,
radiation, thermal-vacuum, vibration, EMC, watchdog recovery or spacecraft bus evidence.
Next gates: run on the target ARM/edge board; measure process RSS, wall latency, energy and thermal
stability; define a hardware-in-the-loop data interface; inject corrupt/partial inputs; record
fault recovery; then perform environmental qualification with a mission partner. Do not claim
TRL 5–6 or orbital readiness until relevant-environment integration and test evidence exists.
