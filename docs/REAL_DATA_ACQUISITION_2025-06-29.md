# Registro de aquisição Sentinel-2 real — 2025-06-29

## Resultado da execução em GitHub Actions

Em 13/12/2026, o job público do Aurora consultou o Earth Search STAC e baixou com sucesso uma pequena janela dos COGs Sentinel-2 L2A. O pipeline gerou um GeoTIFF multibanda e um TraceableReport inicial. A comparação MapBiomas ainda não foi concluída: o endpoint de referência retornou HTTP 403 na primeira tentativa. Nenhuma métrica de comparação foi calculada.

## Metadados observados

| Campo | Valor |
|---|---|
| STAC collection | sentinel-2-l2a |
| STAC item | S2C_23KNT_20250629_0_L2A |
| Aquisição UTC | 2025-06-29T13:18:13.221000Z |
| Cloud cover STAC | 0.001377% |
| AOI WGS84 | [-44.20, -20.15, -44.18, -20.13] |
| CRS do recorte | EPSG:32723 |
| Dimensões | 210 × 222 pixels |
| Resolução | 10 m |
| Bandas | Red/B04, Green/B03, NIR/B08, SWIR1/B11, SWIR2/B12 |
| GeoTIFF produzido | 685.385 bytes |

O pipeline aplicou os metadados raster:bands observados nos assets: scale 0.0001 e offset -0.1 para as cinco bandas. A configuração aplicada está registrada nas tags do GeoTIFF e nos metadados STAC.

## Integridade

- SHA-256 do GeoTIFF de entrada: a226641778e595859655511651262128dbc6bff2d070fd11b28415ebdbcbc6bf
- SHA-256 da configuração: 0fffa3056482d2eca4b73a0253deb3d4fa72843cec59bd2a782e8e4bcb244313
- SHA-256 do relatório inicial do motor: 633a8c16128458ecc16f778118fd9665ac7a64b29b2258464c6253a8d8288f01
- SHA-256 do relatório territorial final, com metadados STAC e estado da referência: 85bbf772956e804c6e79d17c10574eb6b03231274e7748414874ed2c89ff5b56
- SHA-256 do ZIP de evidências do GitHub Actions: 3dbb14068ccedac71b3968f845aa13527a97371e0123a7664781361126447d87

O relatório territorial final foi gerado e arquivado. O estado da referência permanece UNAVAILABLE, com HTTP 403. Nenhuma métrica de concordância foi emitida.

## Licença e redistribuição

O endpoint STAC retornou license="proprietary" no nível da coleção e não declarou licença no item. Esse metadado foi preservado literalmente. Não redistribuir o GeoTIFF baixado nem presumir autorização de redistribuição até verificar os termos aplicáveis ao item e aos assets originais do Sentinel-2/Copernicus.

## Limites

- Esta evidência comprova aquisição e processamento de uma cena Sentinel-2 L2A real.
- O NDVI, NDWI e NBR foram calculados pelo pipeline, mas não foram validados contra pontos de campo.
- O MapBiomas Collection 11 2025 não foi lido na primeira execução porque o endpoint retornou HTTP 403.
- Não há matriz de confusão, acurácia ou Macro F1 de validação territorial nesta evidência.
- Esta execução isolada não comprova TRL 6.

## Referências

- Earth Search STAC: https://earth-search.aws.element84.com/v1
- Item STAC observado: https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/S2C_23KNT_20250629_0_L2A
- MapBiomas Collection 11: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/


## Artefato e CI

- Execução GitHub Actions: https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49123664557
- ZIP de evidências (JSON, Markdown e GeoTIFF de entrada): https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49123664557/artifacts/16679763452
- O job CPU-first, o smoke offline e o benchmark terminaram com sucesso.
- A imagem Docker foi medida em 252 MiB, abaixo do limite de 300 MiB, e o CLI executou no container.
- O GeoTIFF real não foi incluído no GitHub; está retido no artefato de CI. Não redistribuir antes de esclarecer a licença indicada pelo STAC.
