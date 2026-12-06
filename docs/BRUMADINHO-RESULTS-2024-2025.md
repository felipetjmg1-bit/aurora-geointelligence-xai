# Aurora GeoIntelligence XAI — resultados preliminares de Brumadinho (2024–2025)

**Execução de referência:** GitHub Actions, workflow `Brumadinho real-data processing`, run [47643979641](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47643979641).  
**Código:** CPU-first, Python 3.11, Rasterio/NumPy.  
**Área:** município de Brumadinho, IBGE 3109006.

## Fontes e dados efetivamente obtidos

- Sentinel-2 L2A Collection 1, catálogo Element84 Earth Search; assets COG B04, B08 e SCL.
- Limite municipal IBGE em GeoJSON.
- MapBiomas Coleção 11, anos 2024 e 2025, camadas estaduais IDE-Sisema obtidas por WCS.
- CRS de análise MapBiomas: EPSG:32723; resolução de destino: 30 m; categorias reamostradas por nearest-neighbour.
- Raster NDVI Sentinel-2: EPSG:32723, 10 m; B04/B08 corrigidos com scale/offset dos próprios assets; SCL reamostrado por nearest-neighbour para a grade B04/B08.
- Máscara NDVI: classes SCL 4 e 5, pixels válidos dentro do polígono municipal, reflectância somada acima de 0,02 e NDVI dentro de [-1, 1].

## MapBiomas: matriz municipal de transição 2024 → 2025

A comparação foi realizada sobre 710.324 pixels categóricos válidos dentro do limite municipal, equivalentes a aproximadamente 63.929,16 ha na grade de 30 m. Foram identificadas 85 transições distintas entre classes.

| Transição mapeada | Pixels | Área aproximada |
|---|---:|---:|
| Formação Florestal (3) → Mineração (30) | 588 | 52,92 ha |
| Formação Savânica (4) → Mineração (30) | 114 | 10,26 ha |
| **Soma dessas duas transições** | **702** | **63,18 ha** |

Esses números descrevem mudanças entre dois mapas temáticos anuais do MapBiomas. Não são confirmação de desmatamento em campo, não demonstram causalidade e podem refletir revisões de classificação, incertezas de borda ou mudanças reais que exigem verificação independente. A camada de transições e o CSV completo são entregues no artefato do workflow.

## Sentinel-2: primeira comparação NDVI

| Tile | Data 2024 | Data 2025 | Pixels comuns válidos | Média de NDVI 2025 − 2024 | Mediana |
|---|---|---|---:|---:|---:|
| T23KNT | 23/08/2024 | 25/08/2025 | 1.166.452 | +0,0366 | +0,0387 |
| T23KPT | 18/08/2024 | 18/08/2025 | 1.418.424 | +0,0314 | +0,0341 |

**Interpretação limitada:** as médias positivas são estatísticas dos pixels válidos comuns nas janelas recortadas, não uma conclusão de recuperação vegetal ou melhoria ambiental. A cobertura SCL válida da cena T23KNT de 2025 foi baixa (18,97% dos pixels municipais da interseção do tile), então esse par precisa ser substituído ou tratado como cobertura parcial. O tile T23KPT teve cobertura SCL válida de 93,81% em 2024 e 90,88% em 2025.

**Correção de metadados:** o campo STAC `eo:cloud_cover` já está em porcentagem. O valor `0.960824` significa aproximadamente 0,96%, e não 96,08%.

## Limitações e próximos critérios

1. A cobertura válida deve ser medida dentro do polígono municipal, e cada cena deve passar por inspeção visual de nuvens, sombras, haze, saturação e bordas.
2. O pré-processamento está sendo refinado para selecionar cenas pela cobertura SCL efetiva na área, além de nuvens declaradas e proximidade sazonal.
3. MapBiomas é referência temática independente do Sentinel-2, mas não é verdade de campo.
4. Não foi calculada matriz de confusão Sentinel × MapBiomas nem acurácia, precisão, recall, F1 ou IoU nesta etapa.
5. A transição MapBiomas 3/4 → 30 deve ser verificada por interpretação de imagens de maior detalhe, séries temporais, dados oficiais de licenciamento/mineração e, quando possível, validação de campo.
6. Queda de NDVI isolada não significa desmatamento; sazonalidade, manejo agrícola, fogo, seca, solo exposto, água e artefatos atmosféricos podem alterar o sinal.

**Estado:** processamento real e matriz MapBiomas executados; evidência geoespacial preliminar reproduzível. Ainda não é uma validação científica independente do algoritmo de mudança do Aurora.
