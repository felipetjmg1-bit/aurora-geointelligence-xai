# Environmental evidence and decision-support protocol

## What this release adds

The module `src/aurora_geointelligence/environmental_evidence.py` provides:
- windowed raster quality/provenance inspection;
- normalized-difference calculation with invalid-pixel handling;
- configurable threshold classification and an uncertainty-near-threshold mask;
- strict-grid, windowed two-date band differencing with GeoTIFF delta and change-mask outputs;
- SHA-256 provenance and area estimates only for projected CRSs with known linear units;
- a Sentinel-2 L2A Scene Classification Layer (SCL) validity-mask helper with an explicit default exclusion policy;
- Gradio controls for raster inspection and two-scene numerical comparison, including downloadable delta and binary-mask GeoTIFFs.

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

The SCL helper excludes classes 0, 1, 3, 8, 9, 10 and 11 by default. Class 7 remains included and must be reviewed for the study. SCL is not a universal cloud-free guarantee; verify product documentation and inspect masks for each scene.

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

## Application interface

The Gradio interface exposes:
- **Raster inspection:** metadata, SHA-256, valid-pixel fraction and per-band descriptive statistics.
- **Two-date comparison:** aligned GeoTIFF inputs, configurable absolute threshold for band 1, and downloadable delta/mask outputs.
- **Sentinel-2 NDVI:** two-date index calculation, optional SCL filtering, four GeoTIFF products and a static cartographic preview.
- **STAC discovery:** Sentinel-2 L2A scene search by WGS84 bounding box, dates and cloud-cover limit.
- **MapBiomas evaluation:** pixel-level comparison with two annual reference rasters, confusion matrix and standard binary metrics.

The interface now includes public Sentinel-2 STAC catalog discovery and a MapBiomas annual-reference comparison workflow. It does not yet download/assemble Sentinel-2 pixel assets automatically, reproject input rasters, or perform semantic land-cover classification. The NDVI workflow applies SCL when supplied; analysts must prepare co-registered stacks and align categorical reference rasters with nearest-neighbour resampling before comparison.


## Sentinel-2 vegetation-change workflow

`run_sentinel2_ndvi_change` creates a reproducible two-date NDVI evidence package using windowed reads. It exports NDVI for each date, after-minus-before NDVI difference, a binary decline-signal mask and a JSON provenance report.

### Required input preparation

Prepare one multiband GeoTIFF per date on exactly the same grid. For a standard Sentinel-2 L2A stack, a common configuration is:
- B04 red reflectance at 10 m;
- B08 near-infrared reflectance at 10 m;
- SCL Scene Classification Layer, resampled to the selected 10 m grid with **nearest-neighbour** resampling only.

The stack order is user-defined. Enter the 1-based band indices in the interface. The workflow applies each band's Rasterio scale/offset metadata when present; verify that the source product metadata was preserved in the stack. If scale/offset metadata is absent, the workflow uses the stored pixel values as-is, so the operator must verify radiometric comparability before analysis. Do not use bilinear/cubic resampling for categorical SCL values. Both dates must have identical dimensions, CRS and affine transform; the workflow refuses implicit reprojection.

### Interpretation

The output mask marks pixels where NDVI(after) - NDVI(before) is less than or equal to the negative configured threshold, after applying the common valid-pixel and SCL masks. It is a vegetation-index decline signal. It is not a deforestation classifier: seasonality, moisture stress, harvest, fire, phenology, illumination, residual cloud and preprocessing differences can produce similar signals.

For an Amazon study, select seasonally comparable acquisitions and validate the signal against independently interpreted reference samples and an authoritative land-cover/change product. Keep spatially separated and temporally held-out samples for evaluation. Report class-wise precision/recall/F1, omission and commission errors, IoU where appropriate, confidence intervals and coverage/NoData. Do not tune and report performance on the same reference samples.


## Public catalog discovery and reference evaluation

### Sentinel-2 L2A STAC discovery

The module `data_catalog.py` queries the public Element84 Earth Search STAC endpoint for the `sentinel-2-c1-l2a` collection. Search inputs are a WGS84 bounding box, date interval, maximum cloud-cover percentage and result limit. The response contains scene identifiers, acquisition dates, cloud metadata, available asset keys and HTTPS asset links.

This is a public catalog query. The Gradio interface also accepts the B04, B08 and SCL HTTPS asset links from a returned scene and assembles them into a three-band stack using windowed COG reads. The B04 grid is the target grid, B08 is reprojected with bilinear resampling and categorical SCL with nearest-neighbour resampling. Remote asset hosts are restricted to HTTPS AWS S3 domains. Check product processing baseline, metadata, terms and scene quality before use; catalog availability is not guaranteed.

### MapBiomas reference evaluation

The module `environmental_validation.py` compares an Aurora binary change mask with two annual, single-band land-cover reference rasters. It defines reference transition as a user-specified forest class in the first year followed by a non-forest class in the second year. It reports a confusion matrix, precision, recall, F1, IoU and overall accuracy.

Use the official legend for the exact MapBiomas collection and product. Forest class codes are supplied by the analyst and are not hard-coded as universally valid. Both annual rasters and the prediction must be on the exact same grid, CRS and transform; this implementation does not reproject or resample. A MapBiomas annual land-cover transition is a reference proxy, not necessarily a direct observation of the date or cause of clearing. Use independent validation samples and expert review for scientific claims.

Official references:
- MapBiomas downloads: https://brasil.mapbiomas.org/downloads/
- MapBiomas Brazil Collection 11, 30 m coverage: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/
- MapBiomas public Earth Engine asset: `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3`
- Earth Search STAC: https://earth-search.aws.element84.com/v1

### Cartographic preview

The Gradio workflow creates a bounded-size PNG preview of the NDVI difference raster with coordinate axes, CRS label and color scale. The GeoTIFF remains the authoritative georeferenced output. The preview is a static quicklook, not an interactive GIS map or a substitute for inspecting the original raster in a desktop GIS.
