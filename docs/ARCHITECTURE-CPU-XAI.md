# Arquitetura CPU-first XAI

A camada `aurora_xai` complementa `aurora_geointelligence`. Entrada: GeoTIFF multibanda; índices de banda são configurados explicitamente e 1-based. Fórmulas: NDVI=(NIR-Red)/(NIR+Red), NDWI=(Green-NIR)/(Green+NIR), NBR=(NIR-SWIR2)/(NIR+SWIR2). Clusterização: MiniBatchKMeans determinístico sobre bandas selecionadas. Saída: JSON com metadados, estatísticas por cluster e hashes.

A contribuição de banda é a média da magnitude dos centroides padronizados. É uma medida descritiva do agrupamento, não causalidade nem importância validada. Clusters não têm semântica de cobertura do solo sem rótulos de referência.
