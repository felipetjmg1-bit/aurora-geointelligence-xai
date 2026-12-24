# PR handoff: measured CPU and edge resource profile

## Goal
Turn the existing benchmark scripts into an auditable resource profile on actual hardware. Separate synthetic algorithm microbenchmarks from real GeoTIFF I/O measurements.

## Work
1. Inspect and run the existing benchmark entry points:
   - `benchmarks/run_cpu_bench.py`
   - `benchmarks/run_orbital_edge_bench.py`
   - the existing GeoTIFF benchmark workflow.
2. Run on a documented physical target with CPU model, core count, RAM, OS, Python, GDAL/Rasterio, NumPy and scikit-learn versions recorded. Prefer a modest 2–4 vCPU / 1 GB RAM profile where available; do not claim this profile if it was not actually used.
3. Measure wall-clock latency, process peak RSS (not only tracemalloc), CPU utilization where available, input dimensions, bands, dtype, valid-pixel count and output size.
4. Separate cold-start, warm repeated runs and end-to-end GeoTIFF read/processing/write time. Use at least five measured repetitions per workload and report median plus dispersion.
5. Include at least one real, licensed GeoTIFF input for I/O measurements. Keep synthetic arrays in a separate clearly labelled algorithm-only section.
6. Test bounded-memory/windowed processing on increasing raster dimensions. Record failure thresholds rather than silently shrinking or substituting the input.
7. Build the CLI container and record the actual final image size, build command, architecture and image digest. Do not rely on a previously reported size.
8. Publish raw machine-readable JSON/CSV, command lines and environment metadata as workflow artifacts. Make the benchmark reproducible from a clean checkout.

## Acceptance criteria
- [ ] Real-hardware metadata and exact commands are retained.
- [ ] Peak RSS is measured with an OS/process-level method.
- [ ] At least five repetitions are reported with median and dispersion.
- [ ] Real GeoTIFF I/O and synthetic algorithm-only timings are not conflated.
- [ ] No benchmark result is estimated, extrapolated or fabricated.
- [ ] Resource limits and any out-of-memory/failure cases are documented.
- [ ] CPU-only workflow passes; no GPU or paid compute dependency is added.

## Constraints
Do not promise <1 GB RAM or edge readiness until measured. Do not compare results across machines without recording hardware/software differences. No model expansion or architecture rewrite.
