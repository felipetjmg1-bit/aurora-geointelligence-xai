# Aurora GeoIntelligence XAI — resultados preliminares de Brumadinho (2024–2025)

**Execução de referência:** [GitHub Actions run 47644115628](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47644115628), concluído com sucesso em 06/12/2026.  
**Código:** CPU-first, Python 3.11, Rasterio/NumPy.  
**Área:** município de Brumadinho, IBGE 3109006.

## Fontes e dados efetivamente obtidos

- Sentinel-2 L2A Collection 1, catálogo Element84 Earth Search; assets COG B04, B08 e SCL.
- Limite municipal IBGE em GeoJSON.
- MapBiomas Coleção 11, anos 2024 e 2025, camadas estaduais IDE-Sisema obtidas por WCS.
- CRS de análise MapBiomas: EPSG:32723; resolução de destino: 30 m; categorias reamostradas por nearest-neighbour.
- Raster NDVI Sentinel-2: EPSG:32723, 10 m; B04/B08 corrigidos com scale/offset dos próprios assets; SCL reamostrado por nearest-neighbour para a grade B04/B08.
- Máscara NDVI: classes SCL 4 e 5, pixels dentro do polígono municipal, reflectância somada acima de 0,02 e NDVI fisicamente limitado a [-1, 1].
- Seleção de cenas: pré-varredura SCL nos candidatos de menor nuvem, escolhendo o par com maior fração válida dentro do município; desempate por proximidade sazonal e cobertura de nuvens.

## Sentinel-2: cenas selecionadas após pré-varredura SCL

| Tile | Data 2024 | Data 2025 | Gap sazonal | SCL válido 2024 | SCL válido 2025 |
|---|---|---|---:|---:|---:|
| T23KNT | 19/07/2024 | 29/06/2025 | 21 dias | 98,11% | 98,04% |
| T23KPT | 23/08/2024 | 10/08/2025 | 14 dias | 94,00% | 94,30% |

Os valores de `eo:cloud_cover` registrados pelo catálogo foram respectivamente 0,002790%, 0,001377%, 0,006868% e 0,036255%. Esses valores são metadados de cena inteira, não a estimativa de nuvens dentro da área municipal; a cobertura SCL foi medida separadamente na geometria de Brumadinho.

## NDVI: diferenças entre os pares

| Tile | Pixels válidos comuns | Média NDVI 2025 − 2024 | Mediana | P10 | P90 |
|---|---:|---:|---:|---:|---:|
| T23KNT | 6.244.380 | +0,0938 | +0,0797 | +0,0201 | +0,2025 |
| T23KPT | 1.455.052 | +0,0602 | +0,0593 | +0,0025 | +0,1270 |

Os GeoTIFFs de NDVI 2024/2025 e os rasters de diferença foram gerados. As datas de aquisição não são idênticas entre os tiles, portanto os resultados devem ser lidos por tile, não como uma única observação sincrônica de todo o município.

**Interpretação limitada:** diferenças positivas de NDVI não comprovam recuperação vegetal ou melhoria ambiental. Elas podem refletir fenologia, chuva, manejo, diferenças atmosféricas, sensor, solo, água e outras condições. O NDVI aqui é um indicador de triagem, não uma classificação de mudança validada.

## MapBiomas: matriz municipal de transição 2024 → 2025

A comparação foi realizada sobre 710.324 pixels categóricos válidos dentro do limite municipal, equivalentes a aproximadamente 63.929,16 ha na grade de 30 m. Foram identificadas 85 transições distintas entre classes.

| Transição mapeada | Pixels | Área aproximada |
|---|---:|---:|
| Formação Florestal (3) → Mineração (30) | 588 | 52,92 ha |
| Formação Savânica (4) → Mineração (30) | 114 | 10,26 ha |
| **Soma dessas duas transições** | **702** | **63,18 ha** |

Esses números descrevem mudanças entre dois mapas temáticos anuais do MapBiomas. Não são confirmação de desmatamento em campo, não demonstram causalidade e podem refletir revisões de classificação, incertezas de borda ou mudanças reais que exigem verificação independente. A camada de transições e o CSV completo estão no artefato do workflow.

## Limitações e próximos critérios

1. A cobertura SCL passou por triagem espacial, mas cada cena ainda precisa de inspeção visual de nuvens, sombras, haze, saturação, água, fogo e bordas.
2. A comparação Sentinel-2 é por tile e por par temporal; não se deve somar áreas entre tiles sem eliminar sobreposição espacial.
3. MapBiomas é referência temática independente do Sentinel-2, mas não é verdade de campo.
4. Não foi calculada matriz de confusão Sentinel × MapBiomas nem acurácia, precisão, recall, F1 ou IoU nesta etapa.
5. A transição MapBiomas 3/4 → 30 deve ser verificada por interpretação de imagens de maior detalhe, séries temporais, dados oficiais de licenciamento/mineração e, quando possível, validação de campo.
6. Queda de NDVI isolada não significa desmatamento; sazonalidade, manejo agrícola, fogo, seca, solo exposto, água e artefatos atmosféricos podem alterar o sinal.

**Estado:** processamento real de Sentinel-2 e MapBiomas executado, seleção refinada por cobertura SCL, rasters NDVI/delta e matriz de transição gerados. Evidência geoespacial preliminar reproduzível; ainda não é validação científica independente do algoritmo de mudança do Aurora.
