# Environmental evidence and decision-support protocol

## What this release adds

The module `src/aurora_geointelligence/environmental_evidence.py` provides:
- windowed raster quality/provenance inspection;
- normalized-difference calculation with invalid-pixel handling;
- configurable threshold classification and an uncertainty-near-threshold mask;
- strict-grid, windowed two-date band differencing with GeoTIFF delta and change-mask outputs;
- SHA-256 provenance and area estimates only for projected CRSs with known linear units.

These are evidence-generation primitives. They do not establish ecological condition, causal impact, legal compliance, deforestation, water quality, fire severity or environmental degradation without task-specific calibration and independent validation.

## Scientific input requirements

Before interpreting outputs, record:
1. sensor/platform, product level, processing baseline and acquisition timestamp;
2. radiometric scale/offset, atmospheric correction, cloud/shadow/snow masks and saturation handling;
3. band identifiers, wavelength ranges, order and resolution;
4. CRS, pixel size, resampling history and co-registration error;
5. field/reference data source, collection protocol, date, spatial accuracy and class definitions;
6. threshold rationale, uncertainty margin, intended population/region and known limitations.

The quality inspector checks raster metadata, NoData and finite values. It cannot infer cloud contamination, atmospheric quality or calibration validity from pixels alone.

## Temporal change protocol

`run_change_detection(before, after, delta_path, mask_path, ...)` requires identical dimensions, CRS and affine transform. It refuses implicit reprojection/resampling. Output delta is after minus before. The binary mask is a user-thresholded absolute numeric difference, not a semantic change class.

A scientifically defensible change study additionally requires:
- same or cross-calibrated sensors and compatible product levels;
- cloud, shadow, haze, snow, water and invalid-observation masks as appropriate;
- seasonal/phenological matching and illumination checks;
- quantified co-registration and radiometric uncertainty;
- threshold calibration on independent reference data;
- false-positive/false-negative analysis and confidence intervals;
- field review or trusted independent reference evidence.

## Thresholds and uncertainty

`classify_thresholds` accepts project-defined lower/upper limits and marks values near either boundary as uncertain. Thresholds are not universal ecological standards. Store the source, rationale, version, approval and valid geographic/temporal scope for every threshold set.

## Decision governance

For any consequential environmental workflow:
1. Define the decision, responsible authority, legal mandate and acceptable error costs before modeling.
2. Keep an auditable chain from source data to preprocessing, model version, threshold, output and reviewer.
3. Report uncertainty, missing data, coverage gaps, class-specific errors and alternative explanations.
4. Require qualified human review and field verification for high-impact or irreversible actions.
5. Never let this prototype automatically issue enforcement, licensing, sanctions, land restrictions or emergency declarations.
6. Publish a model/data card, validation report, known failure modes and change log.
7. Monitor drift across sensors, seasons, biomes and geographic regions; suspend use when validation no longer applies.

## Validation gates for operational use

- Independent, representative, expert-labeled reference data.
- Spatially and temporally independent holdout sets.
- Precision, recall, F1, confusion matrix, omission/commission errors and calibrated uncertainty.
- Confidence intervals and subgroup results by biome, season, sensor and region.
- Comparison with a transparent baseline and existing authoritative datasets.
- External scientific review, reproducible environment and versioned data/model artifacts.
- Documented approval by the organization legally responsible for the decision.

Passing software tests is not environmental validation. A benchmark on synthetic rasters is not evidence of field accuracy.
