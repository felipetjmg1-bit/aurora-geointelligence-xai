# Minas Gerais pilot: operational data intake

## Purpose

This runbook moves study `aurora-mg-001` from a protocol to a reproducible local-data intake. It deliberately separates **data acquisition**, **technical compatibility**, **cartographic agreement**, and **independent scientific validation**.

The pilot's initial comparison uses Sentinel-2 observations and two annual MapBiomas Collection 11 reference rasters. MapBiomas is a reference map, not field truth. A comparison against it must be reported as cartographic agreement.

## Official sources

- MapBiomas Collection 11: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/
- MapBiomas downloads: https://brasil.mapbiomas.org/downloads/
- IDE-Sisema/MG catalog record: https://idesisema.meioambiente.mg.gov.br/geonetwork/geonetwork/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca
- Sentinel-2 data access (Copernicus Data Space): https://dataspace.copernicus.eu/
- IBGE municipal boundaries: https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html

Use an official source and retain its exact download/asset URL, product identifier, access date, license and attribution. Do not commit large source rasters or restricted data to Git.

## Recommended first pilot

Start with **one manageable area in Minas Gerais**, not the whole state mosaic. Use the same area for:
- a Sentinel-2 surface-reflectance observation with documented acquisition date and cloud mask;
- MapBiomas Collection 11 annual maps for two selected years, preferably a pair with a clear research rationale;
- an official municipal/area boundary for clipping and reporting.

Choose the municipality and years only after confirming that matching Sentinel-2 scenes and MapBiomas assets are available. Do not silently substitute years or products. A municipality boundary is an analysis mask, not ground truth.

## Prepare the local files

Place three GeoTIFFs on the machine running the project:
- multiband Sentinel-2 observation;
- MapBiomas reference for the earlier year;
- MapBiomas reference for the later year.

All three must be clipped/reprojected to the same exact grid before intake. Preserve originals separately. Use nearest-neighbour resampling for categorical MapBiomas classes. Do not resample categorical labels with bilinear or cubic interpolation. Record the original and derived file hashes and every processing step.

## Generate the intake manifest

Install the project dependencies, then run:

```bash
python scripts/prepare_mg_pilot.py \
  --sentinel2 data/sentinel2_mg.tif \
  --reference-before data/mapbiomas_2020_mg.tif \
  --reference-after data/mapbiomas_2025_mg.tif \
  --output pilot-data/minas-gerais/intake-manifest.json
```

The script records SHA-256, dimensions, band count, data types, CRS, affine transform, bounds, resolution, NoData, band descriptions, scales, offsets and raster tags. It exits with status 2 when grids do not match. It does not download, reproject, classify, mask clouds or label samples.

## Analyst gate before analysis

Do not continue to model comparison until the manifest is reviewed and the following are recorded:
1. Sentinel-2 product ID, tile, acquisition date, processing level, surface-reflectance scaling, band names/order and cloud-mask method.
2. MapBiomas collection, annual layer, legend/version, class codes, license, attribution and source URL.
3. Area boundary source/version and CRS.
4. Grid alignment method, resampling method, NoData policy and valid-pixel coverage.
5. Research target and operational definition of change, agreed before looking at test results.

For forest-to-nonforest screening, explicitly define the forest class-code set from the exact MapBiomas legend version. Do not assume class codes from another collection. The existing change evaluator accepts class codes as input, but its output is only a proxy transition comparison.

## Evidence levels and publication language

- **Intake manifest generated:** local files and metadata inventoried.
- **Grid check passed:** technical alignment confirmed.
- **Map comparison executed:** agreement with a cartographic reference measured.
- **Independent validation:** only after a frozen prediction is assessed against independently interpreted, date-appropriate reference evidence using a probability sample and documented uncertainty.

Never report the ESA WorldCover or MapBiomas provider's published accuracy as Aurora accuracy. Do not claim field validation, causal deforestation detection or environmental decision readiness from map agreement alone.

## Current state

This repository change adds the intake utility and runbook. It does **not** mean that source rasters have been acquired or that the Minas Gerais pilot has produced empirical results. The next concrete milestone is to place the three authorized GeoTIFF inputs in the local workspace and generate the manifest.
