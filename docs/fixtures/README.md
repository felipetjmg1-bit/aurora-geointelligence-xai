# Fixture GeoTIFF sintética Aurora

Execute `python scripts/generate_synthetic_geotiff_fixture.py --output data/aurora_synthetic_4band_masked_256.tif`.

Requer `numpy` e `rasterio`. O arquivo gerado tem 256 × 256 pixels, quatro bandas float32, CRS EPSG:4326, compressão DEFLATE, armazenamento tiled e máscara interna de pixels inválidos.

**Limite de uso:** dados artificiais determinísticos para testes de engenharia. Não representam satélite, não descrevem área real e não podem sustentar conclusões ambientais ou métricas de acurácia geográfica.

Metadados esperados: `docs/fixtures/aurora-synthetic-geotiff-metadata.json`.
