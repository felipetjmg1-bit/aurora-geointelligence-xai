# Aurora GeoIntelligence XAI

## Evolução CPU-first XAI e trilha de maturidade

## Oferta comercial e primeiro piloto

- [Oferta comercial inicial](docs/COMMERCIAL_OFFER.md): escopo, entregáveis, limitações e preço-piloto sugerido (interno, sujeito à aprovação).
- [Ficha de entrada de cliente](docs/CLIENT_INTAKE.md): dados e autorizações necessários antes da análise.
- [Runbook de entrega](docs/DELIVERY_RUNBOOK.md): segurança, execução, controle de qualidade e encerramento.
- [Prospecção comercial](docs/SALES_PIPELINE.md): segmentos, fluxo de prospecção e mensagem inicial.
- [Lista inicial de prospecção](docs/INITIAL_PROSPECT_LIST.md): organizações com aderência temática e contatos institucionais públicos para validação individual.
- [Evidência de aquisição 30/12/2026](docs/VALIDATION_RUN_2026-12-30.md): cena Sentinel-2 real, hashes, falha 403 do MapBiomas e ressalva de licença.\n- [Modelo de proposta](docs/PROPOSAL_TEMPLATE.md): documento de orçamento e aceite.
- [Minuta de contrato](docs/CONTRATO_SERVICOS_DIGITAIS_MODELO.md): rascunho para revisão jurídica antes de uso.
- [Aviso de privacidade](docs/AVISO_PRIVACIDADE_RASCUNHO.md): inventário e texto-base LGPD, sujeito a validação dos provedores reais.

> A interface Gradio atual não implementa autenticação, autorização multiusuário ou quotas por cliente. Não use a instância pública para dados confidenciais. O primeiro piloto deve ser processado em ambiente privado e isolado, conforme o runbook.


**Tese executiva:** Geointeligência Explicável, Soberania de Dados e Eficiência CPU-First. O processamento foi projetado para execução local em CPU, com bandas configuráveis, proveniência SHA-256 e relatórios que tornam explícitos os limites das inferências. Os dados permanecem sob controle do operador; nenhum serviço GPU ou endpoint pago é requisito da camada mínima.

A camada adicional src/aurora_xai/ oferece CLI para GeoTIFF multibanda com bandas explicitamente mapeadas, NDVI, NDWI (Green-NIR), NBR (NIR-SWIR2), agrupamento MiniBatchKMeans e relatório JSON com hashes SHA-256. Ela não substitui o pipeline histórico por janelas em aurora_geointelligence.

### Segurança da interface

A interface Gradio usa bind local (`127.0.0.1`) por padrão. Qualquer bind fora de localhost/loopback exige `AURORA_AUTH_USERNAME` e `AURORA_AUTH_PASSWORD`; consulte [docs/SECURITY.md](docs/SECURITY.md). Autenticação básica não substitui HTTPS/TLS e controles de produção.

### Instalação e execução em três passos

    # 1. Clone e entre no projeto
    git clone https://github.com/felipetjmg1-bit/aurora-geointelligence-xai.git
    cd aurora-geointelligence-xai

    # 2. Instale a camada leve e CPU-first
    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-aurora-xai.txt
    export PYTHONPATH=src

    # 3. Analise um GeoTIFF de cinco bandas (Red, Green, NIR, SWIR1, SWIR2)
    python -m aurora_xai analyze --input cena.tif --output relatorio.json

Para outra ordem de bandas, use --bands red:3,green:2,nir:4,swir1:5,swir2:6. Índices são 1-based. A CLI limita a cena a 4 milhões de pixels para respeitar memória; cenas maiores devem ser recortadas/reamostradas ou processadas pelo pipeline windowed existente. O comando instalado após pip install -e . é aurora-xai.

### Caso territorial reproduzível

Aquisição pública estrita e comparação cartográfica:

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac --fetch-mapbiomas-reference --output cases/validation_case_01/outputs/brumadinho_2025_report.json

A aquisição consulta Sentinel-2 L2A no Earth Search STAC, exige o asset SCL e mascara pixels sem dados, defeituosos, sombras, nuvens, cirrus e neve antes dos índices. Também tenta ler por janela o GeoTIFF MapBiomas Brasil, Coleção 11, ano 2025, resolução nominal de 30 m. O agrupamento e a calibração dos códigos de referência são ajustados na metade oeste; a metade leste é mantida como holdout espacial. O resultado é **concordância com produto cartográfico**, não verdade de campo. Se o endpoint de referência estiver inacessível, o relatório preserva a cena Sentinel-2 e registra reference_status=UNAVAILABLE e o erro, sem inventar métricas. Para uma referência local, use --mapbiomas-reference /caminho/referencia.tif; acrescente --strict-reference para exigir a comparação e retornar erro quando ela falhar.

Teste offline, somente de software:

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --allow-synthetic-fallback

A fixture sintética é identificada como SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE e não pode ser usada para calcular concordância ambiental.

### Maturidade técnica e evidências

| Dimensão | Evidência implementada | O que ainda falta para TRL 6 |
|---|---|---|
| Ingestão | GeoTIFF, CRS, bounds, resolução, bandas e descoberta STAC | Aquisição real bem-sucedida, item/licença e cadeia de custódia arquivados |
| Índices | NDVI, NDWI e NBR, com proteção a denominador zero | Verificação por sensor, reflectância, máscaras e especialista |
| Clusterização | MiniBatchKMeans com seed fixa | Avaliação em outras cenas/condições e estabilidade temporal |
| XAI | Estatísticas por cluster e contribuição descritiva de bandas | Validação das explicações com especialistas |
| Referência externa | Comparação espacial com MapBiomas 2025, holdout oeste/leste e métricas | Pontos de campo/alta resolução, incerteza e revisão independente |
| Proveniência | SHA-256 da entrada, configuração e relatório normalizado | Retenção controlada, assinatura e auditoria externa |
| CI | Testes, lint, smoke CLI, fixture offline e job de aquisição pública | Evidência de execução operacional e acompanhamento |
| Benchmark | Script medido em 256², 512² e 1024² | Repetições em hardware-alvo 2–4 vCPU e RSS real |
| Container | Dockerfile multi-stage CLI | Build concluído e imagem final comprovada abaixo de 300 MB |

**Status honesto:** o código, os testes unitários e o harness de aquisição estão implementados. A comparação MapBiomas é uma referência cartográfica, não verdade de campo. A job pública do GitHub Actions tenta adquirir os dados sem fallback e arquiva o resultado quando bem-sucedida. Até existir artefato com item STAC, raster, metadados, métricas e revisão em ambiente relevante, não declarar TRL 6 concluído.

Benchmark sintético medido no host: PYTHONPATH=src python benchmarks/run_cpu_bench.py. Os resultados são dados de desempenho do código com arrays sintéticos, não observações ambientais. tracemalloc não contabiliza necessariamente toda memória nativa; medir RSS no hardware-alvo antes de afirmar o teto de RAM.

Docker CLI:

    docker build -f Dockerfile.xai -t aurora-xai:cpu .
    docker image inspect aurora-xai:cpu --format '{{.Size}}'
    docker run --rm aurora-xai:cpu analyze --help

Protocolo detalhado: docs/TRL6_VALIDATION_PROTOCOL.md.


### Aurora Orbital X-37: edge inference

O módulo de borda está integrado ao pacote principal, sem substituir o pipeline geoespacial
existente. Ele executa triagem heurística de nuvens, desvio espectral robusto, mapa XAI PGM/PPM
e pacote de alerta com hashes SHA-256 da entrada e do payload.

Execução determinística sem cena externa:

    PYTHONPATH=src python -m aurora_geointelligence.orbital_edge_pipeline --output outputs/orbital-edge

Execução com GeoTIFF (bandas 1-based; documente a correspondência do sensor):

    PYTHONPATH=src python -m aurora_geointelligence.orbital_edge_pipeline --input cena.tif --bands 1,2,3,4,5 --output outputs/cena

Teste e benchmark:

    PYTHONPATH=src pytest -q tests/test_orbital_edge_pipeline.py
    PYTHONPATH=src python benchmarks/run_orbital_edge_bench.py

Documentação de maturidade, limitações e caminho HIL: [docs/ORBITAL_X37_EDGE.md](docs/ORBITAL_X37_EDGE.md).
A saída é uma triagem de desvio espectral, não confirmação de desmatamento, incêndio ou foco térmico.


### Verificação contínua do módulo de borda

O workflow `Aurora GeoIntelligence CPU CI` inclui a regressão `tests/test_orbital_edge_pipeline.py` e publica `benchmarks/orbital_edge_results.json` como artefato de execução. Consulte a aba Actions para o resultado associado ao commit.
