# Plano de escalabilidade CPU-first

## Decisão de arquitetura

A próxima etapa do Aurora GeoIntelligence XAI prioriza **processamento de GeoTIFF por janelas (windowed I/O)** antes da introdução de modelos supervisionados.

O núcleo atual com MiniBatchKMeans permanece como baseline não supervisionado. Não será substituído até que a leitura em blocos, os limites de memória, a reprodutibilidade e a rastreabilidade estejam medidos.

## Diagnóstico do estado atual

O fluxo legado em `core.py` lê todas as bandas do GeoTIFF para um array NumPy e aplica limites de tamanho/quantidade de pixels. O MiniBatchKMeans é executado sobre a pré-visualização RGB, não sobre todos os pixels científicos do raster. Portanto, o estado atual é adequado a um MVP de inspeção, mas ainda não representa processamento integral escalável de cenas grandes.

## Fundação adicionada nesta etapa

O módulo `src/aurora_geointelligence/raster_windows.py` introduz:

- Iteração de GeoTIFFs por janelas espaciais, com tamanho padrão de 512 × 512.
- Leitura de bandas selecionadas com índices 1-based.
- Conversão de NoData/máscaras para NaN.
- Transformação geoespacial específica de cada janela.
- Hash SHA-256 em streaming com blocos de 64 KiB por padrão.

Os testes usam GeoTIFF sintético e verificam cobertura total dos pixels, dimensões de borda, NoData, seleção de bandas e hash.

**Limite importante:** esta fundação ainda não está conectada ao fluxo Gradio de análise ponta a ponta. O fluxo legado permanece intacto. Não anunciar suporte irrestrito a GeoTIFFs gigantes até concluir a integração e os benchmarks.

## Fases recomendadas

### Fase 1 — I/O e memória (prioridade imediata)

1. Integrar o leitor por janelas ao pipeline de análise sem materializar o raster completo.
2. Gerar preview por amostragem/visão geral em memória limitada.
3. Calcular estatísticas por acumuladores online, ignorando NoData, NaN e infinitos.
4. Fazer o ajuste do MiniBatchKMeans em amostras determinísticas de pixels válidos e aplicar o modelo por janela.
5. Escrever máscaras e derivados por janela, preservando CRS e transform.
6. Medir pico de RAM, tempo, tamanho de arquivo e pixels processados em cenas sintéticas e abertas.

Critérios de aceite: resultados reproduzíveis com seed fixa; nenhum array do tamanho integral da cena no caminho de execução; cobertura de pixels válidos documentada; teste de bordas e NoData; benchmark repetível em CPU.

### Fase 2 — Rastreabilidade e XAI

1. Incluir SHA-256 do arquivo de entrada, tamanho, dimensões, CRS, transform, bandas e NoData.
2. Registrar versão do schema do relatório, parâmetros, seed, versões de bibliotecas e estratégia de amostragem.
3. Registrar estatísticas por janela e agregadas, sem expor dados sensíveis.
4. Distinguir claramente evidência computacional, explicação visual e interpretação humana.
5. Manter o relatório `analysis_report.json` como artefato auditável, sem chamá-lo de cadeia de custódia legal.

### Fase 3 — Modelos supervisionados

Somente após a Fase 1 e a Fase 2:

- Criar uma interface de modelos desacoplada do leitor de raster.
- Começar com RandomForest ou ExtraTrees do scikit-learn, CPU-only.
- Exigir amostras rotuladas, procedência, licença e protocolo de divisão espacial/temporal.
- Medir métricas por classe (precision, recall, F1, matriz de confusão) em conjunto de teste independente.
- Registrar modelo, hiperparâmetros, versão, classes e limitações no JSON.
- Não apresentar acurácia sem referência anotada e avaliação independente.

## Restrições preservadas

- CPU-first; sem PyTorch, TensorFlow ou exigência de GPU.
- Dependências alinhadas ao stack já adotado: Rasterio, NumPy, Pillow, scikit-learn, Gradio e pytest.
- MiniBatchKMeans continua disponível como baseline exploratório.
- Nenhum cluster será rotulado automaticamente como água, vegetação, solo ou construção.
- Nenhum desempenho ou precisão será declarado sem benchmark executado.

## Próximo marco verificável

Integrar `iter_raster_windows` ao pipeline principal e produzir um benchmark com pelo menos três tamanhos de GeoTIFF, registrando RAM máxima, tempo total, pixels válidos, tamanho dos artefatos e hash SHA-256.
