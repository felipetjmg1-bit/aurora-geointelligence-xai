# Aurora GeoIntelligence XAI: evidence register and release gates

**Repository:** https://github.com/felipetjmg1-bit/aurora-geointelligence-xai  
**Study protocol:** aurora-mg-001  
**Last reviewed:** 2026-12-09

This register separates engineering verification, processing of real source data, agreement with cartographic references, and independent scientific validation. These evidence levels are not interchangeable.

## Evidence currently available

| Evidence | Source | What it supports | What it does not support |
|---|---|---|---|
| CPU CI, wheel build, syntax, lint and pytest | GitHub Actions ci.yml | Software/package behavior on tested runners | Environmental accuracy or field validity |
| Synthetic GeoTIFF fixture and intake manifest | synthetic-engineering-evidence.yml artifact | Deterministic software smoke test, metadata handling and grid checks | Satellite observation, MapBiomas evidence or environmental results |
| Streaming GeoTIFF benchmark | benchmark-results/ci-2026-12-05.json | Measured runtime/RSS for generated synthetic rasters | Performance guarantees on arbitrary real scenes |
| Brumadinho Sentinel-2 and MapBiomas processing | [Workflow run 47644115628](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47644115628) | Processing of the source assets documented in the results report | Independent validation or proof of causality |
| NDVI × MapBiomas exploratory comparison | [Workflow run 47644352720](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47644352720) | Descriptive cross-tabulation of two mapped products | Validated change detection or ground truth |
| Independent reference sampling/evaluation tooling | scripts/independent_validation.py | Preparation and evaluation workflow after independent interpretation | Actual validation until qualified labels and evidence exist |

## Real-data Brumadinho evidence

The report docs/BRUMADINHO-RESULTS-2024-2025.md documents a completed run using Sentinel-2 L2A assets, the IBGE municipal boundary, and MapBiomas Collection 11 through IDE-Sisema. It records scene dates, tiles, SCL valid-pixel fractions, NDVI summaries and MapBiomas transition counts.

Interpretation constraints:
- NDVI differences are descriptive and can reflect phenology, rainfall, management, atmospheric conditions, soil, water and co-registration effects.
- MapBiomas 2024→2025 transitions describe agreement/differences between annual thematic maps. They are not field-confirmed deforestation.
- The two Sentinel-2 tile pairs were acquired on different dates. Interpret tile-level summaries separately.
- No independent reference labels were reported. Therefore no Aurora precision, recall, F1, IoU or overall accuracy is established.

## Synthetic engineering evidence

The workflow Aurora synthetic engineering evidence creates three small GeoTIFFs with a fixed random seed, runs the intake manifest utility, computes known synthetic class transitions, and uploads a report containing SHA-256 hashes.

Every output is marked:
- evidence_type = synthetic_engineering_fixture
- scientific_validity = false

The fixture is deliberately not labelled as Brumadinho or as real Minas Gerais data. It is a regression/smoke-test artifact only.

## Official data-source register

1. **Copernicus Data Space Ecosystem (CDSE):** Sentinel catalogue, browser and APIs.  
   https://dataspace.copernicus.eu/  
   STAC API documentation: https://documentation.dataspace.copernicus.eu/APIs/STAC.html  
   STAC endpoint: https://stac.dataspace.copernicus.eu/v1/
2. **INPE Data:** Sentinel-2 L1C/L2A and STAC services.  
   https://data.inpe.br/dados/sentinel-2/
3. **MapBiomas Brasil:** downloads, assets, ATBD, legend codes and validation points.  
   https://brasil.mapbiomas.org/downloads/  
   Collection 11 method documentation: https://brasil.mapbiomas.org/downloads/documentos-e-notas-tecnicas/
4. **IDE-Sisema/MG:** MapBiomas Collection 11 state metadata record.  
   https://idesisema.meioambiente.mg.gov.br/geonetwork/geonetwork/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca
5. **IBGE:** municipal boundary and territorial meshes.  
   https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html
6. **INPE TerraBrasilis:** PRODES/DETER datasets and metadata.  
   https://terrabrasilis.dpi.inpe.br/downloads/

### Acquisition caveats

- MapBiomas direct GeoTIFF download page currently directs users to Earth Engine assets and clipped exports; the project must retain the exact asset ID, export parameters, access date, license and file hash.
- Sentinel-2 L2A products provide surface reflectance and scene-classification layers. Record product ID, acquisition datetime, processing baseline, band names, native resolution, scale/offset and cloud-mask procedure.
- Use the official IBGE 2025 municipal mesh for final administrative clipping. The IBGE API boundary used by the discovery workflow is an acquisition aid and must have its version/quality recorded.
- PRODES/DETER only corroborates the phenomena and geographic/biome domains covered by those products. It is not a universal reference label for all Minas Gerais.

## Release gates

A public software release may be prepared after:
- CI passes for the supported Python matrix;
- package wheel installs and the Gradio entry point starts;
- security/dependency findings are triaged and documented;
- synthetic evidence workflow succeeds;
- the PR review findings are resolved.

An environmental/scientific claim requires additional gates:
- exact source files and provenance are frozen and hashed;
- CRS, affine transform, scale/offset, nodata, cloud mask and grid compatibility are reviewed;
- the target phenomenon and prediction threshold are defined before examining test labels;
- independent, date-appropriate reference evidence is interpreted by qualified reviewers;
- sampling weights, spatial separation, class support, uncertainty and confidence intervals are reported;
- an independent reviewer checks the protocol and results.

Do not use "scientifically validated", "field validated", "certified", or an Aurora accuracy percentage until those scientific gates are completed.
