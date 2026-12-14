# Registro de aquisição Sentinel-2 real — 2025-06-29

## Resultado reproduzível

Em 13/12/2026, o GitHub Actions consultou o Earth Search STAC e adquiriu uma janela real Sentinel-2 L2A para a AOI aproximada de Brumadinho/MG. O relatório territorial completo foi gerado, com metadados STAC, máscara SCL, métricas espectrais e hashes. A comparação com MapBiomas não foi concluída porque o endpoint do GeoTIFF retornou HTTP 403. O relatório registra esse estado e não cria métricas de referência fictícias.

## Metadados da cena

| Campo | Valor |
|---|---|
| STAC collection | sentinel-2-l2a |
| STAC item | S2C_23KNT_20250629_0_L2A |
| Aquisição UTC | 2025-06-29T13:18:13.221000Z |
| Plataforma | Sentinel-2C |
| Cloud cover STAC | 0.001377% |
| AOI WGS84 | [-44.20, -20.15, -44.18, -20.13] |
| CRS | EPSG:32723 |
| Dimensões | 210 × 222 pixels |
| Resolução | 10 m |
| Bandas | Red/B04, Green/B03, NIR/B08, SWIR1/B11, SWIR2/B12 |
| Asset SCL | 20 m, reamostrado por vizinho mais próximo |
| GeoTIFF produzido | 685.672 bytes |

A escala e o offset declarados em raster:bands foram aplicados às cinco bandas: scale=0.0001 e offset=-0.1. O asset SCL foi exigido. A máscara remove classes 0, 1, 3, 7, 8, 9, 10 e 11. Nesta AOI, 0 de 46.620 pixels foram removidos, consistente com o valor muito baixo de cobertura de nuvens informado no item STAC. A máscara foi aplicada mesmo sem remover pixels.

## Estatísticas espectrais observadas

| Índice | Pixels válidos | Média | Desvio padrão |
|---|---:|---:|---:|
| NDVI | 46.602 | 0.722534 | 0.598126 |
| NDWI (Green-NIR) | 46.612 | -0.771809 | 0.584212 |
| NBR (NIR-SWIR2) | 46.620 | 0.632935 | 0.474124 |

Os IDs dos quatro clusters são grupos espectrais não supervisionados. Não representam classes temáticas validadas. As contribuições percentuais das bandas são descrições relativas do agrupamento, não explicações causais.

## Integridade

- SHA-256 do GeoTIFF de entrada com tags e máscara SCL: 1c5adb5aa8c24f1addfa96c9fc3cf376fb90915abcb0d5b8cf54f2d700970417
- SHA-256 da configuração: 0fffa3056482d2eca4b73a0253deb3d4fa72843cec59bd2a782e8e4bcb244313
- SHA-256 do relatório territorial final: 21ac405e874fb1784591d3d1002e82ee8c75e81613aa2b7795ee6721d502a718
- SHA-256 do ZIP de evidências: 085f4665648ace095a34ad1b9c4ea374dc60f834f0882044d1f43fbd5f6dbeb3

## Referência externa: pendente

O pipeline tentou ler a janela da Coleção 11 do MapBiomas 2025 (30 m, Landsat, CC BY 4.0), mas o endpoint público respondeu HTTP 403. O relatório registra reference_status=UNAVAILABLE. Nenhuma matriz de confusão, acurácia global, acurácia balanceada ou Macro F1 foi calculada.

A comparação pode ser repetida com um GeoTIFF de referência obtido legitimamente, usando --mapbiomas-reference /caminho/referencia.tif. Use --strict-reference para que a execução retorne erro se a comparação não for concluída. A referência cartográfica não é verdade de campo.

## Licença e redistribuição

O item STAC não declarou licença no nível do item; a coleção retornou license="proprietary". Esse metadado foi preservado literalmente. Não redistribuir o GeoTIFF nem presumir autorização até verificar os termos dos assets originais Sentinel-2/Copernicus. O raster não foi commitado no repositório; permanece no artefato de CI.

## CI, benchmark e container

- Execução: https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49124026156
- Artefato ZIP com report.json, report.md e GeoTIFF: https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/49124026156/artifacts/16680506256
- Testes CPU-first, lint, fixture offline e benchmark: sucesso.
- Docker CLI: 252 MiB, abaixo do limite de 300 MiB; smoke test do CLI no container: sucesso.
- Benchmark mais recente: ver BENCHMARKS.md. Usa arrays sintéticos determinísticos, não dados ambientais.

## Conclusão

Esta execução comprova aquisição e processamento de uma cena Sentinel-2 real, rastreabilidade SHA-256, aplicação da máscara SCL, testes automatizados e container CPU-first dentro do limite de tamanho. Não comprova acurácia temática nem TRL 6. A validação cartográfica continua pendente até a referência externa estar acessível e a comparação ser concluída.
