# PR handoff: Aurora Orbital X-37 edge hardening

## Goal
Harden the existing `aurora_geointelligence.orbital_edge_pipeline` for reliable local CPU execution and prepare a defensible edge demonstration. This is not flight qualification.

## Work
1. Audit the current CLI contract for NPY and GeoTIFF input, 1-based band mapping, output directory behavior and manifest fields.
2. Add tests for malformed files, truncated NPY, corrupt GeoTIFF, missing CRS/transform, missing bands, unsupported dtype, empty arrays, NaN/Inf, nodata-heavy rasters and mismatched dimensions.
3. Ensure source files are never overwritten by outputs; reject output/source path collisions and aliases.
4. Verify deterministic outputs for fixed inputs and seed, including canonical JSON, PGM/PPM maps and SHA-256 integrity fields.
5. Test that alert payload hashes can be independently recomputed and that changing source bytes changes the source digest.
6. Exercise bounded-memory behavior on larger rasters and record measured peak RSS and latency. Avoid loading a full raster when windowed access is required.
7. Make error messages actionable and ensure failed runs do not leave a misleading success manifest or partial alert marked valid.
8. Keep the cloud-brightness heuristic and scene-relative anomaly screening described accurately. They are not validated cloud products, thermal detectors, deforestation classifiers or causal models.
9. If an ARM/edge board is available, run and record the same test/benchmark suite there. If unavailable, record that hardware validation remains pending.

## Acceptance criteria
- [ ] Regression tests cover all listed malformed and edge-case inputs.
- [ ] Input/output collision protection is tested.
- [ ] Determinism and SHA-256 verification tests pass.
- [ ] Partial failures cannot produce a success-looking alert package.
- [ ] CPU test suite and CLI smoke pass.
- [ ] Measured RSS/latency and target hardware are recorded where actually tested.
- [ ] Docs distinguish desktop/edge software tests from hardware-in-loop and orbital qualification.

## Constraints
Preserve the existing module and interfaces where possible. No GPU, PyTorch/TensorFlow dependency, external paid service, flight-readiness claim or new parallel project. Do not claim TRL 5–6 or orbital readiness without relevant-environment and hardware evidence.
