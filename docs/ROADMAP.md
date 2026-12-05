# Roadmap / Roteiro de evolução

## Português

### Estado atual verificável

- Núcleo CPU-first com Gradio, MiniBatchKMeans como baseline exploratório e índices espectrais opcionais por bandas explicitamente selecionadas.
- GeoTIFF processado em duas passagens por janelas, com amostragem limitada, máscara derivada georreferenciada e relatório JSON.
- Testes automatizados presentes em `tests/`; workflows ativos em `.github/workflows/`.
- CI principal: `.github/workflows/ci.yml`; consulte a execução correspondente antes de declarar uma revisão aprovada.
- Empacotamento Docker em `Dockerfile`; instruções em `docs/DOCKER.md`.
- Benchmark sintético de CPU/RAM em `scripts/benchmark_streaming_geotiff.py`, executado isoladamente por tamanho e publicado como artefato pelo workflow `.github/workflows/geotiff-benchmark.yml`.
- Baseline supervisionado RandomForest CPU em `model_validation.py`, com separação por blocos espaciais. É um módulo independente, ainda não conectado à interface ou ao fluxo GeoTIFF.
- Contrato de adaptadores opcionais em `foundation_models.py`, com validação de sensor/bandas e verificação SHA-256 de checkpoints locais. O registro não inclui modelos concretos nem pesos.

### Próximas fases

1. **Fase 1 — engenharia reproduzível:** manter CI em push e pull request; validar sintaxe, dependências, suíte completa e build Docker.
2. **Fase 1.1 — dados geoespaciais de maior porte:** medir memória/RSS, tempo e I/O em cenas reais autorizadas. O limite de upload padrão é 100 MB; ampliar exige validação de servidor, armazenamento temporário, segurança e recursos. Não anunciar suporte a uploads de gigabytes antes dessa entrega.
3. **Fase 2 — integração de modelos fundamentais:** implementar adaptadores concretos para Prithvi, SatMAE, Clay ou alternativas após revisão de licença, pesos, sensor, bandas, normalização e custo CPU. O contrato já existe, mas os modelos ainda não estão conectados.
4. **Fase 3 — tarefas supervisionadas especializadas:** criar módulos independentes para água, vegetação e áreas construídas somente após obter dados rotulados compatíveis. Publicar precision, recall, F1, matriz de confusão, protocolo e limitações.
5. **Fase 4 — XAI verificável:** implementar explicações compatíveis com o modelo efetivamente usado. Medir fidelidade por ablação/perturbação e estabilidade. Não chamar overlays de agrupamento de explicações causais.
6. **Fase 5 — rigor científico:** benchmarks com EuroSAT, BigEarthNet ou MapBiomas conforme licença, sensor e tarefa; separar treino/teste espacialmente e evitar vazamento por pixels vizinhos.
7. **Fase 6 — análise multitemporal:** alinhar cenas por CRS, resolução, extensão e condições comparáveis; implementar detecção de mudança com dados de referência e avaliação independente.
8. **Fase 7 — publicação e operação:** documentação bilíngue, versionamento de modelos/dados, SBOM e revisão externa antes de alegações operacionais.

Os marcos são metas de engenharia, não resultados já alcançados. Nenhuma acurácia, capacidade multitemporal, classificação semântica ou explicabilidade avançada será anunciada sem implementação e evidência de validação.

## English

### Verifiable current state

- CPU-first Gradio core with MiniBatchKMeans as an exploratory baseline and optional indices based on explicitly selected bands.
- GeoTIFF processing uses a two-pass windowed pipeline, bounded sampling, georeferenced derived masks and a JSON report.
- Automated tests are in `tests/`; active workflows are in `.github/workflows/`.
- Main CI: `.github/workflows/ci.yml`; inspect the corresponding run before describing a revision as passing.
- Docker packaging: `Dockerfile`; see `docs/DOCKER.md`.
- Synthetic CPU/RAM benchmark: `scripts/benchmark_streaming_geotiff.py`, isolated by raster size and published by `.github/workflows/geotiff-benchmark.yml`.
- Supervised CPU RandomForest baseline in `model_validation.py`, using spatial block separation. It remains separate from the UI and GeoTIFF pipeline.
- Optional adapter contract in `foundation_models.py`, including sensor/band checks and local checkpoint SHA-256 verification. No concrete foundation model or weights are bundled.

### Next phases

1. **Phase 1 — reproducible engineering:** keep CI on pushes and pull requests; validate syntax, dependencies, the full test suite and Docker build.
2. **Phase 1.1 — larger geospatial data:** measure memory/RSS, runtime and I/O on authorized real scenes. The default upload limit is 100 MB; larger uploads require separate server, temporary-storage, security and resource validation. Do not claim multi-gigabyte support before that work is complete.
3. **Phase 2 — foundation-model integration:** implement concrete adapters for Prithvi, SatMAE, Clay or alternatives only after reviewing licenses, weights, sensors, bands, normalization and CPU cost. The contract exists, but these models are not yet connected.
4. **Phase 3 — specialized supervised tasks:** build water, vegetation and built-up modules only after obtaining compatible labeled data. Publish precision, recall, F1, confusion matrix, protocol and limitations.
5. **Phase 4 — verifiable XAI:** implement explanations appropriate to the actual model. Measure fidelity through ablation/perturbation and stability. Do not describe clustering overlays as causal explanations.
6. **Phase 5 — scientific rigor:** benchmark with EuroSAT, BigEarthNet or MapBiomas as appropriate to license, sensor and task; use spatially separated train/test data to avoid neighboring-pixel leakage.
7. **Phase 6 — multitemporal analysis:** align scenes by CRS, resolution, extent and comparable conditions; implement change detection with reference data and independent evaluation.
8. **Phase 7 — publication and operations:** bilingual documentation, model/data versioning, SBOM and external review before operational claims.

These milestones are engineering goals, not completed results. No accuracy, semantic classification, multitemporal capability or advanced explainability claim should be made without implementation and validation evidence.
