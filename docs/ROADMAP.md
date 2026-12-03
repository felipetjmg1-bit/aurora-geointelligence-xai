# Roadmap / Roteiro de evolução

## Estado atual

O MVP possui interface Gradio, leitura de imagens, metadados raster, agrupamento visual MiniBatchKMeans e pipeline GeoTIFF de duas passagens com amostragem limitada e inferência por janelas. Máscara e índice derivados preservam a referência geoespacial. A automação CI está ativa no GitHub Actions.

## Próximas fases

1. **Fase 1.1 — engenharia e desempenho:** consolidar testes de casos extremos, protocolo de benchmark, medição em hardware-alvo, documentação e segurança operacional.
2. **Fase 2 — dados e validação:** selecionar datasets abertos com licença confirmada, anotações documentadas e separação espacial de treino/validação/teste.
3. **Fase 3 — modelos supervisionados CPU-first:** comparar RandomForest e ExtraTrees como baselines somente após definir tarefa, atributos, rótulos e métricas.
4. **Fase 4 — XAI:** integrar explicações apropriadas ao modelo, medir fidelidade/estabilidade e registrar incerteza e limitações.
5. **Fase 5 — análise temporal e especialistas:** avaliar mudança entre cenas e módulos específicos para água, vegetação e urbanização, cada um com dados de referência e validação independente.
6. **Fase 6 — validação externa e publicação:** revisão científica, benchmark reproduzível, auditoria de segurança e release com evidências.

## Guardrails científicos

- MiniBatchKMeans é agrupamento não supervisionado, não classificação semântica.
- A visualização de clusters não é XAI nem evidência causal.
- Green-SWIR é identificado como MNDWI; a seleção correta das bandas depende do sensor e do produto.
- Não inferir poluição química apenas de imagens ópticas.
- Não declarar acurácia sem rótulos de referência e protocolo independente.
- Não anunciar integração, modelo ou desempenho antes de implementar e testar.

## English summary

The current MVP provides a Gradio interface, raster metadata, visual MiniBatchKMeans clustering, and a two-pass windowed GeoTIFF pipeline. The next milestones prioritize measured CPU/RAM performance, spatially independent reference data, CPU-friendly supervised baselines, model-appropriate explainability, and independent validation. No scientific accuracy or production readiness is claimed.
