# Protocolo de validação territorial e evidência TRL 6

## Objetivo

Este protocolo compara a segmentação espectral CPU-first do Aurora com um produto cartográfico externo e preserva a distinção entre concordância cartográfica e verdade de campo.

## Fontes

1. Sentinel-2 L2A via Earth Search STAC (coleção sentinel-2-l2a), com COGs públicos e metadados por asset. O item STAC, data, cobertura de nuvens, licenças declaradas e raster:bands são incorporados ao relatório.
2. MapBiomas Brasil, Coleção 11, mapa anual de cobertura e uso da terra de 2025, resolução nominal de 30 m, baseado em mosaicos Landsat. O produto é público sob CC BY 4.0 com atribuição. A leitura é feita por janela via GDAL /vsicurl/, sem baixar deliberadamente o raster nacional completo.

## Método

- O Sentinel-2 é recortado para uma AOI aproximada em Brumadinho/MG.
- As bandas Red, Green, NIR, SWIR1 e SWIR2 são lidas dos assets STAC. scale e offset são aplicados quando declarados em raster:bands; valores ausentes assumem 1 e 0, respectivamente, e essa decisão fica nos metadados.
- O asset SCL é exigido e reamostrado por vizinho mais próximo para a grade de 10 m. São mascarados os códigos 0, 1, 3, 7, 8, 9, 10 e 11 (no-data, pixels defeituosos, sombras, não classificados, nuvens e neve/cirrus). A máscara, a quantidade de pixels removidos e a URL do asset entram na proveniência.
- Bandas SWIR são reamostradas para a grade Red/B04 usando bilinear. A referência categórica MapBiomas é reamostrada por vizinho mais próximo.
- A metade oeste é usada para ajustar o MiniBatchKMeans e mapear cada cluster para o código MapBiomas majoritário.
- A metade leste é mantida como holdout espacial e pontuada com acurácia global, acurácia balanceada, macro F1, matriz de confusão e métricas por código.
- O random_state e a divisão espacial são fixos. O relatório inclui SHA-256 da cena e do conteúdo normalizado do relatório.

## Limites de interpretação

MapBiomas é uma referência cartográfica externa, não observação de campo nem verdade absoluta. A página oficial de pontos de validação descreve 85.152 amostras da Coleção 9 interpretadas para 1985–2024; não as tratamos como rótulos de validação para o mapa da Coleção 11 de 2025. A comparação mede concordância com o produto cartográfico e pode refletir erros e diferenças metodológicas/temporais do próprio produto. Uma AOI pequena pode não conter classes suficientes. Os resultados não devem ser generalizados para outras regiões, datas, sensores ou classes.

Para validação científica forte, ainda são necessários pontos de campo ou referência independente de maior resolução, protocolo amostral documentado, análise de incerteza e revisão por especialista. Não se declara TRL 6 apenas com a execução desse pipeline.

## Reprodução

Aquisição pública estrita, sem fallback:

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac --fetch-mapbiomas-reference --output cases/validation_case_01/outputs/brumadinho_2025_report.json

Somente aquisição Sentinel-2:

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac

Teste offline de software, sem evidência territorial:

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --allow-synthetic-fallback

## Proveniência e licenças

- Earth Search: https://earth-search.aws.element84.com/v1
- Sentinel-2 L2A collection metadata: https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a
- MapBiomas Cobertura 30 m / Coleção 11: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/
- MapBiomas downloads: https://brasil.mapbiomas.org/downloads/
- MapBiomas pontos de validação e descrição do período 1985–2024: https://brasil.mapbiomas.org/downloads/pontos-de-validacao/
- Licença MapBiomas: CC BY 4.0 (atribuição obrigatória).

Conservar o relatório JSON, GeoTIFF recortado, item STAC e metadados de licença junto ao pacote de evidências. Verificar os termos de uso vigentes antes de redistribuir rasters.
