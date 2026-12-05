# Validation plan

## Current declared state

CPU-first Gradio application for image/raster inspection, visual clustering and optional spectral indices. The default clustering is unsupervised visual grouping. It does not assign semantic land-cover labels and does not establish model accuracy or supervised-model explainability.

An optional foundation-model adapter contract is available in `src/aurora_geointelligence/foundation_models.py`. The registry is empty by default; there are no bundled Prithvi, SatMAE or Clay checkpoints, and no automatic model downloads. See `docs/FOUNDATION-MODELS.md`.

## Local reproduction

Use Python 3.11 in a clean virtual environment:

~~~bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
# .venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
PYTHONPATH=src python -m pytest -q
python app.py
~~~

## Required validation before a public release

- [ ] CI workflow `.github/workflows/ci.yml` completes successfully on a clean GitHub runner.
- [ ] PNG/JPEG/TIFF/GeoTIFF input paths are tested.
- [ ] CRS, affine transform, nodata and acquisition metadata are checked against synthetic fixtures.
- [ ] Corrupt, oversized, unsupported and adversarial files fail safely.
- [ ] NDVI/NDWI band ordering is explicit and documented for each sensor; no sensor assumptions are silently inferred.
- [ ] Output JSON and archive are deterministic where intended and contain provenance/parameters.
- [ ] Memory and runtime are measured on documented CPU hardware.
- [ ] Demo uses synthetic or openly licensed data with attribution.
- [ ] Any foundation-model adapter declares license, architecture, sensor, band order, normalization and checkpoint SHA-256.
- [ ] Model checkpoints are verified locally; no silent download or unverified weight loading is allowed.
- [ ] README, limitations and release notes match observed behavior.

## Benchmark evidence

The synthetic GeoTIFF benchmark is implemented in `scripts/benchmark_streaming_geotiff.py` and can be run with:

~~~bash
python scripts/benchmark_streaming_geotiff.py
~~~

The GitHub Actions workflow `.github/workflows/geotiff-benchmark.yml` publishes a JSON artifact. Its values describe the GitHub runner and synthetic scenes, not all deployment hardware or real satellite scenes.

## Evidence record

The main CI workflow is `.github/workflows/ci.yml`. Inspect its latest run for the commit under review before claiming the revision passes. A successful test/build run is engineering evidence, not independent scientific validation.
