# PR handoff: Brumadinho real-data operational validation

## Goal
Execute and audit the real-data acquisition path already implemented in `cases/validation_case_01/run_validation_case.py`. This is an operational evidence task, not a new model or a claim of scientific certification.

## Work
1. Run the strict, non-synthetic command from the repository root:
   ```bash
   PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac --fetch-mapbiomas-reference --output cases/validation_case_01/outputs/brumadinho_2025_report.json
   ```
2. Do not pass `--allow-synthetic-fallback`. If either public source is unavailable, record the exact failure and preserve the run as incomplete. Never substitute synthetic data.
3. Preserve the selected Sentinel-2 STAC item JSON, item ID, acquisition datetime, geometry/AOI, cloud metadata, asset URLs, raster:bands scale/offset, SCL asset, declared licence and retrieval timestamp.
4. Preserve the MapBiomas Collection 11 2025 reference metadata, product/version, licence/attribution, raster grid and retrieval details.
5. Retain the source rasters or legally redistributable clipped assets, report JSON, run log, software revision and SHA-256 manifest. Check terms before publishing source data.
6. Independently inspect alignment, masks, nodata, CRS, transform, valid-pixel counts, class coverage and spatial holdout split. Verify the west/east split is applied as documented.
7. Recompute reported metrics from the retained arrays/artifacts and check confusion matrix totals and per-class support.
8. Clearly label results as agreement with the MapBiomas cartographic product, not field truth. Do not use MapBiomas as independent ground truth for validating MapBiomas itself.
9. If independent, date-appropriate field/high-resolution reference labels are available from a documented source, record their provenance and expert interpretation separately. If not available, explicitly leave scientific accuracy validation pending.

## Acceptance criteria
- [ ] A non-synthetic run log and machine-readable report are attached to the PR or workflow artifact.
- [ ] Exact STAC item, source dates, licence/attribution and hashes are recorded.
- [ ] No synthetic fallback was used for any reported territorial result.
- [ ] CRS, affine transform, grid alignment, masks, class support and holdout are independently checked.
- [ ] Metrics can be recomputed from retained artifacts.
- [ ] Limitations and unavailable inputs are stated; no TRL 6 completion claim is made.
- [ ] Tests and docs validation pass.

## Constraints
Do not invent acquisition success, labels, metrics, dates, licence or expert review. Do not commit credentials, personal data or restricted source files. Keep the current Brumadinho scope; do not add another municipality or model family.
