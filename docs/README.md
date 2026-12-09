# Documentação Aurora Geointelligence XAI

Use este índice para navegar pela documentação da plataforma Aurora GeoIntelligence XAI. Os documentos distinguem funcionalidades implementadas, métodos propostos, validações necessárias e iniciativas relacionadas; uma meta ou item de roadmap não é uma capacidade já entregue.

## Começar

| Documento | Para quem / assunto |
|---|---|
| [README principal](../README.md) | Manifesto bilíngue, estado do projeto, arquitetura resumida, quickstart e links do ecossistema. |
| [Resumo](ABSTRACT.md) | Escopo e contribuição demonstrável, em português e inglês. |
| [Especificação técnica](TECHNICAL_SPECIFICATION.md) | Formatos, dependências, limites de upload, baseline, índices e saídas. |
| [Arquitetura](ARCHITECTURE.md) | Fluxo da aplicação, núcleo analítico, metadados, dados e diagrama. |
| [Descoberta e metadados do GitHub](DISCOVERABILITY.md) | Descrição, topics e critérios para não insinuar tecnologias ou vínculos não comprovados. |

## Dados e estudos

| Documento | Para quem / assunto |
|---|---|
| [Aquisição de dados de Minas Gerais](DATA-ACQUISITION-MINAS-GERAIS.md) | Fontes oficiais, exportação MapBiomas C11 pelo Earth Engine e preparação dos GeoTIFFs. |
| [Estudo de Minas Gerais](MINAS-GERAIS-STUDY.md) | Área de referência estadual, fontes oficiais, estratificação por bioma/município e protocolo de avaliação. |
| [Evidência ambiental real](MINAS-GERAIS-REAL-EVIDENCE.md) | Pipeline reproduzível de área por classe e transições entre GeoTIFFs MapBiomas. |

## Projetos e evidência

| Documento | Para quem / assunto |
|---|---|
| [Dossiê do ecossistema](ECOSYSTEM.md) | Aurora Geointelligence XAI/Oráculo X-37, Aurora DREX, Cristal/Quartzo 5D e Ybyrá, com status e não alegações. |
| [Roadmap](ROADMAP.md) | Etapas futuras condicionadas a implementação, licença, dados e avaliação. |
| [Limitações](LIMITATIONS.md) | Restrições técnicas e usos que não são recomendados. |
| [Protocolo de validação](VALIDATION_PROTOCOL.md) | Dados de referência, métricas, separação espacial e critérios para uma avaliação futura. |
| [Metodologia científica](SCIENTIFIC_METHODOLOGY.md) | Premissas e metodologia de pesquisa. |
| [Novidade e anterioridade](RESEARCH_NOVELTY.md) | Matriz de referências e afirmações de contribuição. |
| [Avaliação de modelos](MODEL_EVALUATION.md) | Comparação documentada de pesos públicos e seleção da engine opcional (Fase 2). |
| [Revisão de QA](QA_REVIEW.md) | Achados de qualidade e segurança da revisão sênior de 16/11/2026 e correções aplicadas. |

## Governança e colaboração

| Documento | Para quem / assunto |
|---|---|
| [Governança de dados](DATA_GOVERNANCE.md) | Licenças, proveniência, metadados e dados sensíveis. |
| [Segurança](SECURITY.md) | Relato responsável de vulnerabilidades e limites operacionais. |
| [Contribuição](CONTRIBUTING.md) | Issues, pull requests e contribuições reproduzíveis. |
| [Citação](../CITATION.cff) | Metadados para citar o repositório. |

O código-fonte está em [`src/aurora_geointelligence/`](../src/aurora_geointelligence/), a interface em [`app.py`](../app.py), os testes em [`tests/`](../tests/) e diagramas em [`assets/`](../assets/). O workflow de testes está ativo em [`.github/workflows/tests.yml`](../.github/workflows/tests.yml); a cópia de referência permanece em [`GITHUB_ACTIONS_WORKFLOW.yml`](GITHUB_ACTIONS_WORKFLOW.yml).
