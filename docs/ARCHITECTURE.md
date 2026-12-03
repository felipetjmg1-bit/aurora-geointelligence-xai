# Arquitetura técnica

## Escopo atual

Aurora GeoIntelligence XAI é um MVP CPU-first para inspeção de imagens e rasters. O fluxo GeoTIFF usa processamento em duas passagens, amostragem limitada, MiniBatchKMeans e inferência por janelas. O resultado é agrupamento visual não semântico.

## Componentes

- `app.py`: interface Gradio e validação de entradas da interface.
- `src/aurora_geointelligence/core.py`: fluxo de imagens comuns, metadados, preview, agrupamento RGB e exportação.
- `src/aurora_geointelligence/raster_windows.py`: leitura Rasterio por janelas, conversão de máscaras/NoData para NaN e SHA-256 em streaming.
- `src/aurora_geointelligence/streaming_analysis.py`: pipeline GeoTIFF de duas passagens, saída georreferenciada e relatório.
- `tests/`: fixtures sintéticas e testes de regressão.
- `scripts/benchmark_streaming_geotiff.py`: benchmark isolado por processo para estimar tempo e pico de RSS.

## Fluxo GeoTIFF

1. Validar arquivo, dimensões e parâmetros.
2. Primeira passagem: percorrer janelas, excluir pixels inválidos e construir amostra limitada e determinística.
3. Ajustar percentis de visualização e MiniBatchKMeans na amostra.
4. Segunda passagem: prever rótulos por janela e escrever máscara GeoTIFF com CRS, transform e NoData.
5. Quando solicitado, calcular índice espectral por janela e gravar raster derivado.
6. Construir previews limitados, calcular hash SHA-256 da entrada e exportar relatório JSON e arquivos derivados.

## Limites de memória

O pipeline evita materializar a cena raster inteira em um único array NumPy. A memória ainda depende do tamanho da janela, número de bandas lidas, buffers de amostragem, GDAL, scikit-learn e previews. Portanto, "bounded-memory" não significa memória constante nem capacidade ilimitada. O limite de upload atual também restringe o tamanho do arquivo compactado, não a complexidade total de descompressão.

## Reprodutibilidade e proveniência

O relatório registra parâmetros, versões de runtime, hash SHA-256 da entrada, contagens e estratégia de processamento. O hash identifica os bytes de entrada; não prova autoria, origem, integridade anterior ao recebimento ou cadeia de custódia legal.

## Semântica e XAI

MiniBatchKMeans produz grupos numéricos sem rótulos temáticos. A paleta e a sobreposição são visualizações, não explicações causais. A sigla XAI descreve a direção planejada do produto; a versão atual ainda não fornece explicabilidade de modelo supervisionado.

## Segurança operacional

Não há autenticação, autorização multiusuário, isolamento de tenants ou política de retenção configurável na demo. Não hospede dados sensíveis ou restritos sem controles adicionais. Faça validação de entrada, limite recursos e execute em ambiente isolado.
