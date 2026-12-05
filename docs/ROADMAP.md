# Roadmap / Roteiro de evolução

## Português

### Estado atual verificável

- Núcleo CPU-first com Gradio, MiniBatchKMeans como baseline exploratório e índices espectrais opcionais por bandas explicitamente selecionadas.
- GeoTIFF processado em duas passagens por janelas, com amostragem limitada, máscara derivada georreferenciada e relatório JSON.
- Testes automatizados presentes em `tests/`; workflows ativos em `.github/workflows/`.
- CI principal: `.github/workflows/ci.yml`. O resultado de cada execução deve ser conferido na aba Actions antes de declarar uma revisão aprovada.
- Empacotamento Docker disponível em `Dockerfile`; instruções em `docs/DOCKER.md`.

### Próximas fases

1. **Fase 1 — engenharia reproduzível:** manter CI obrigatório em push e pull request; validar sintaxe, dependências e suíte completa; consolidar um único fluxo principal de CI; registrar artefatos e resultados de benchmark.
2. **Fase 1.1 — dados geoespaciais de maior porte:** manter leitura por janelas e medir memória/RSS, tempo e I/O em cenas reais autorizadas. O limite atual de upload da aplicação é 100 MB; ampliar esse limite exige validação de servidor, armazenamento temporário, segurança e consumo de recursos. Não anunciar suporte a uploads de gigabytes antes dessa entrega.
3. **Fase 2 — baseline supervisionado espacial:** módulo opcional RandomForest CPU em `src/aurora_geointelligence/model_validation.py`, com GroupShuffleSplit por blocos, métricas por classe e diagnóstico de permutação. Requer amostras rotuladas confiáveis; ainda não está ligado à interface nem ao fluxo GeoTIFF. Consulte `docs/SPATIAL_VALIDATION.md`.
4. **Fase 3 — modelos geoespaciais pré-treinados:** avaliar Prithvi, SatMAE, Clay e alternativas por licença, arquitetura, bandas/sensores suportados, tamanho dos pesos, custo de inferência CPU e reprodutibilidade. Integrar por adaptadores opcionais, sem tornar pesos grandes dependência obrigatória. Manter MiniBatchKMeans como baseline/fallback.
5. **Fase 4 — tarefas supervisionadas especializadas:** criar módulos independentes para água, vegetação e áreas construídas somente após obter dados rotulados compatíveis. Publicar métricas por classe (precision, recall, F1, matriz de confusão), protocolo e limitações.
6. **Fase 5 — XAI verificável:** implementar explicações compatíveis com o modelo efetivamente usado. Começar por importância de bandas e perturbações controladas; avaliar SHAP/LIME ou métodos de atribuição apenas quando houver adaptador adequado. Medir fidelidade por ablação/perturbação e estabilidade. Não chamar overlays de agrupamento de explicações causais.
7. **Fase 6 — rigor científico:** benchmarks com EuroSAT, BigEarthNet ou MapBiomas conforme licença, sensor e tarefa; separar treino/teste espacialmente e evitar vazamento por pixels vizinhos; publicar métricas e scripts reproduzíveis.
8. **Fase 7 — análise multitemporal:** alinhar cenas por CRS, resolução, extensão e condições comparáveis; implementar detecção de mudança com dados de referência e avaliação independente.
9. **Fase 8 — publicação e operação:** documentação bilíngue, versionamento de modelos/dados, SBOM e revisão externa antes de alegações operacionais.

Os marcos são metas de engenharia, não resultados já alcançados. Nenhuma acurácia, capacidade multitemporal, classificação semântica ou explicabilidade avançada será anunciada sem implementação e evidência de validação.

## English

### Verifiable current state

- CPU-first Gradio core with MiniBatchKMeans as an exploratory baseline and optional indices based on explicitly selected bands.
- GeoTIFF processing uses a two-pass windowed pipeline, bounded sampling, georeferenced derived masks and a JSON report.
- Automated tests are present in `tests/`; active workflows are stored in `.github/workflows/`.
- Main CI workflow: `.github/workflows/ci.yml`. Check each run in the GitHub Actions tab before describing a revision as passing.
- Docker packaging is available in `Dockerfile`; see `docs/DOCKER.md`.

### Next phases

1. **Phase 1 — reproducible engineering:** keep CI on pushes and pull requests; validate syntax, dependencies and the full test suite; consolidate one primary CI workflow; retain benchmark artifacts and results.
2. **Phase 1.1 — larger geospatial data:** preserve windowed I/O and measure memory/RSS, runtime and I/O on authorized real scenes. The application upload limit is currently 100 MB. Raising it requires separate validation of the server, temporary storage, security and resource consumption. Do not claim multi-gigabyte uploads until this work is complete.
3. **Phase 2 — pretrained geospatial models:** evaluate Prithvi, SatMAE, Clay and alternatives by license, architecture, supported bands/sensors, weight size, CPU inference cost and reproducibility. Integrate optional adapters without making large weights mandatory. Keep MiniBatchKMeans as baseline/fallback.
4. **Phase 3 — specialized supervised tasks:** create independent water, vegetation and built-up modules only after obtaining compatible labeled data. Publish per-class precision, recall, F1, confusion matrix, protocol and limitations.
5. **Phase 4 — verifiable XAI:** implement explanations appropriate to the model actually used. Start with band importance and controlled perturbations; evaluate SHAP/LIME or attribution methods only when a suitable adapter exists. Measure fidelity through ablation/perturbation and stability. Do not describe clustering overlays as causal explanations.
6. **Phase 5 — scientific rigor:** benchmark with EuroSAT, BigEarthNet or MapBiomas as appropriate to license, sensor and task; use spatially separated train/test data to avoid neighboring-pixel leakage; publish metrics and reproducible scripts.
7. **Phase 6 — multitemporal analysis:** align scenes by CRS, resolution, extent and comparable conditions; implement change detection with reference data and independent evaluation.
8. **Phase 7 — publication and operations:** bilingual documentation, model/data versioning, SBOM and external review before operational claims.

These milestones are engineering goals, not completed results. No accuracy, semantic classification, multitemporal capability or advanced explainability claim should be made without implementation and validation evidence.
