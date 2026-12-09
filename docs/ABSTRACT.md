# Abstract / Resumo

## Português

O AURORA GEOINTELLIGENCE XAI é uma plataforma de processamento geoespacial CPU-first para inspeção de imagens e análise reproduzível. A versão inicial lê imagens PNG, JPEG e TIFF/GeoTIFF, expõe metadados disponíveis, cria uma pré-visualização, agrupa pixels por semelhança de cor com MiniBatchKMeans e permite calcular NDVI ou NDWI quando a pessoa pesquisadora informa explicitamente as bandas. A interface Gradio exporta um pacote com imagens derivadas e relatório JSON rastreável.

Os agrupamentos não são classes de cobertura do solo; NDVI/NDWI não constituem prova de condição ambiental; não há conjunto anotado que sustente métricas de acurácia. O MVP não contém pesos de modelo de sensoriamento remoto, dados STAR.VISION nem integração com o programa OSE. A contribuição técnica documentada é a integração aberta e auditável desses componentes, com parâmetros rastreáveis, limites explícitos e evolução orientada por validação independente.

## English

AURORA GEOINTELLIGENCE XAI is a CPU-first geospatial processing platform for image inspection and reproducible analysis. The initial version reads PNG, JPEG and TIFF/GeoTIFF imagery, exposes available metadata, creates a preview, groups pixels by color similarity using MiniBatchKMeans, and optionally computes NDVI or NDWI when the researcher explicitly supplies band indices. Its Gradio interface exports derived images and a traceable JSON report.

Clusters are not land-cover classes; NDVI/NDWI are not proof of environmental conditions; and no annotated reference dataset is available to support accuracy metrics. This MVP contains no remote-sensing pretrained model weights, STAR.VISION data, or OSE-program integration. Its documented technical contribution is an open and auditable integration of these components, with traceable parameters, explicit limitations and validation-driven evolution.
