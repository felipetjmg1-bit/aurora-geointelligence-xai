# Aurora GeoIntelligence XAI — TRL readiness statement

**Status date:** 13 December 2026  
**Implementation branch:** feat/trl6-cpu-first-xai  
**Pull request:** https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/pull/39

## Verified in automation

- Python 3.11 CPU-first package tests, lint and CLI smoke passed in GitHub Actions.
- Deterministic offline fixture passed and is explicitly marked as synthetic software-test data.
- Public Sentinel-2 L2A scene acquired from Earth Search STAC: item S2C_23KNT_20250629_0_L2A, acquisition 2025-06-29T13:18:13.221Z.
- Sentinel-2 Scene Classification Layer (SCL) was required and applied with nearest-neighbour resampling. Invalid classes 0, 1, 3, 7, 8, 9, 10 and 11 are excluded. Zero pixels in this AOI matched those excluded classes.
- Input, configuration and report SHA-256 values are recorded in the archived TraceableReport.
- Docker CLI image measured at 252 MiB and passed the 300 MiB gate; container CLI smoke passed.
- CPU benchmark ran at 256², 512² and 1024² on a four-logical-core Azure runner. The data arrays are synthetic, so these are software-performance measurements, not satellite throughput claims.

## Evidence

- Public acquisition and validation attempt: https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49124026156
- Archived JSON, Markdown summary and input GeoTIFF: https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49124026156/artifacts/16680506256
- Real-data acquisition record: docs/REAL_DATA_ACQUISITION_2025-06-29.md
- Reproducible benchmark report: BENCHMARKS.md
- Validation method and limitations: docs/TRL6_VALIDATION_PROTOCOL.md

## Open blockers before claiming TRL 6

1. MapBiomas Collection 11 2025 raster endpoint returned HTTP 403 from the GitHub Actions environment. The report records reference_status=UNAVAILABLE; no agreement metrics were generated. A legally obtained local reference GeoTIFF can be supplied with --mapbiomas-reference, and --strict-reference enforces success.
2. The available MapBiomas map is a cartographic reference, not field truth. Independent field/high-resolution reference samples and a documented sampling protocol are still needed for scientific accuracy claims.
3. The prototype has not yet been demonstrated in a stakeholder's operational environment.
4. The 252 MiB Docker image was measured on a GitHub-hosted runner. RSS and latency must still be measured on the intended 2–4 vCPU, sub-1 GB target device.

## Maturity conclusion

The repository now contains a reproducible CPU-first prototype, a real Sentinel-2 acquisition, SCL quality masking, deterministic XAI reports, CI, benchmarks and a size-gated container. This is stronger engineering evidence than the initial MVP, but it is **not yet sufficient to certify TRL 6**. The external reference and relevant-environment demonstration remain open.
