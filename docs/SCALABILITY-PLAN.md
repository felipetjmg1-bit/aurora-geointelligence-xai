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

**Integração concluída nesta etapa:** `core.run_analysis` encaminha TIFF/GeoTIFF para `streaming_analysis.run_geotiff_analysis`. O Gradio continua usando a mesma assinatura de entrada/saída. O fluxo faz duas passagens: amostra limitada e determinística para ajustar o MiniBatchKMeans; depois previsão e escrita por janela em GeoTIFF derivado. PNG/JPEG permanecem no caminho legado. O limite de upload de 100 MB continua aplicado. Não anunciar desempenho irrestrito para arquivos gigantes antes dos benchmarks em diferentes máquinas e tamanhos.

## Fases recomendadas

### Fase 1 — I/O e memória (prioridade imediata)

1. [Concluído] Integrar o leitor por janelas ao pipeline de análise sem materializar o raster completo.
2. [Concluído] Gerar preview de dimensão limitada.
3. [Concluído] Contar pixels válidos e inválidos por passagem, ignorando NoData e valores não finitos.
4. [Concluído] Ajustar MiniBatchKMeans em amostra determinística limitada, com reservoir ponderado pela quantidade de pixels válidos de cada janela, e aplicar o modelo por janela.
5. [Concluído] Escrever máscara derivada por janela, preservando CRS e transform.
6. [Concluído] Adicionar benchmark CPU/RAM com processos isolados e artefato JSON no GitHub Actions.\n7. [Concluído] Vetorizar estatísticas por cluster com `numpy.bincount`, reduzindo máscaras booleanas temporárias por janela.\n8. [Concluído] Evitar recompressão ZIP de PNG e GeoTIFF já comprimidos; manter DEFLATE no relatório JSON.\n9. [Concluído] Ampliar a matriz padrão para cenas sintéticas de 512², 1024², 2048² e 4096².\n10. [Concluído] Alinhar janelas aos blocos nativos de GeoTIFF tiled, preservando fallback para blocos striped, heterogêneos ou maiores que o limite.

Critérios de aceite: resultados reproduzíveis com seed fixa; nenhum array do tamanho integral da cena no caminho de execução; cobertura de pixels válidos documentada; teste de bordas e NoData; benchmark repetível em CPU. A suíte CPU CI, o benchmark CPU/RAM e a verificação automatizada da interface Gradio concluíram com sucesso na revisão anterior. A nova alteração de alinhamento de janelas será validada novamente pelo CI acionado no commit atual.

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

## Evidência do benchmark sintético (2026-12-03)

Execução automatizada no GitHub Actions, Python 3.11.18, Linux x86_64, com cada tamanho em processo isolado. GeoTIFFs sintéticos de três bandas, todos os pixels válidos, blocos de 512 × 512 e amostra limitada a 100.000 pixels.

| Cena | Pixels | Tempo | Pico RSS do processo |
|---|---:|---:|---:|
| 512 × 512 | 262.144 | 0,292 s | 241,74 MB |
| 1024 × 1024 | 1.048.576 | 0,353 s | 265,47 MB |
| 2048 × 2048 | 4.194.304 | 0,887 s | 298,32 MB |

Ao aumentar a quantidade de pixels em 16 vezes, o pico RSS observado cresceu cerca de 56,58 MB nesta execução. Isso é um sinal favorável para a estratégia de janelas e amostra limitada, mas não prova consumo constante de memória nem permite extrapolar para qualquer sensor, número de bandas, compressão, GDAL ou máquina. O RSS inclui o custo-base do processo Python e das bibliotecas carregadas. Estes dados são de cenas sintéticas, não de validação com imagens de satélite reais.

O JSON integral, com bytes de entrada/saída, pixels válidos e hashes SHA-256, está versionado em [docs/benchmarks/2026-12-03-streaming-geotiff.json](benchmarks/2026-12-03-streaming-geotiff.json). O artefato bruto do workflow também foi publicado no GitHub Actions.

## Próximos marcos verificáveis

1. Repetir os benchmarks em mais de uma máquina e com GeoTIFFs reais representativos, incluindo NoData, diferentes quantidades de bandas e compressões.
2. Medir baseline do fluxo antigo em cenas pequenas para comparação justa.
3. Adicionar métricas de qualidade/estabilidade dos clusters e cenários com dados incompletos.
4. Só depois iniciar o modelo supervisionado, com amostras rotuladas e validação espacial/temporal independente.

