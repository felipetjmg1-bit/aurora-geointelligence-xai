---
title: Aurora GeoIntelligence XAI
emoji: 🌎
colorFrom: green
colorTo: blue
sdk: gradio
app_file: app.py
python_version: "3.11"
---

# Aurora GeoIntelligence XAI

[![CI Passing](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/workflows/ci.yml)


<p align="center">
  <img src="PROJECT-OVERVIEW.svg" alt="Diagrama de funcionalidades de Aurora GeoIntelligence XAI" width="100%">
</p>


**Plataforma CPU-first de inspeção e evidências geoespaciais.** O Aurora combina processamento GeoTIFF por janelas, índices espectrais opcionais, análise multitemporal Sentinel-2, validação espacial contra referências e relatórios rastreáveis. Os resultados são evidências numéricas para revisão humana, não decisões ambientais autônomas.

## Problema e objetivo

O projeto oferece um fluxo local e reproduzível para explorar imagens PNG, JPEG, TIFF e GeoTIFF, visualizar grupos de cores e registrar parâmetros e metadados disponíveis. É uma aplicação CPU-first para inspeção e exploração geoespacial e observação da Terra, com atenção a processamento acessível e transparência técnica no contexto brasileiro.

## O que está implementado

- Interface Gradio em `app.py`, limitada à apresentação e aos callbacks.
- Orquestração e validação de entradas em `src/aurora_geointelligence/services.py` e `security.py`.
- Núcleo numérico em `core.py`, `streaming_analysis.py`, `environmental_evidence.py` e `environmental_validation.py`.
- Leitura de PNG/JPEG pelo fluxo em memória e GeoTIFF pelo pipeline de duas passagens com I/O por janelas.
- Amostragem limitada e determinística para ajuste do `MiniBatchKMeans`, seguida de inferência sobre todos os pixels válidos por janela.
- Exportação de máscara GeoTIFF derivada preservando CRS/transform do original.
- Hash SHA-256, contagem de pixels válidos, parâmetros e tempo de execução no relatório JSON.
- Cálculo opcional de índice espectral por janela e exportação GeoTIFF quando solicitado.
- Cálculo opcional de NDVI/MNDWI somente quando a pessoa usuária seleciona explicitamente as bandas.
- Relatório JSON e pacote de resultados com imagens derivadas.
- Suíte `pytest` com cenas GeoTIFF sintéticas para análise, alinhamento temporal, NDVI/SCL, validação MapBiomas, holdout espacial, segurança de uploads/URLs e integração dos serviços.

**CPU-first:** o fluxo obrigatório usa NumPy, Rasterio e scikit-learn clássico; não adiciona PyTorch, TensorFlow nem exige GPU. Adaptadores de foundation models permanecem opcionais e não carregam checkpoints automaticamente.

## Como executar

Consulte também o [guia de instalação do pacote e construção do wheel](docs/INSTALLATION.md).

### Docker (ambiente reproduzível)

```bash
docker build -t aurora-geointelligence-xai .
docker run --rm -p 7860:7860 aurora-geointelligence-xai
```

Acesse `http://localhost:7860`. Consulte [docs/DOCKER.md](docs/DOCKER.md) para limites, montagem de dados e detalhes de execução.


Requisitos: Python 3.11 e dependências do sistema exigidas pelo Rasterio/GDAL conforme a plataforma.

```bash
git clone https://github.com/felipetjmg1-bit/aurora-geointelligence-xai.git
cd aurora-geointelligence-xai
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -e .
aurora-geointelligence
```

A instalação editável registra o pacote `aurora_geointelligence` e o comando `aurora-geointelligence`. Para instalar ferramentas de desenvolvimento e testes, use `python -m pip install -e ".[dev]"`. A execução direta por `python app.py` continua suportada para desenvolvimento. Abra o endereço local informado pelo Gradio (por padrão, porta 7860). A aplicação lê a variável opcional `PORT`; não exige chave de API para o fluxo local.

Para validar o artefato de distribuição antes de publicar:

```bash
python -m pip install build
python -m build
python -m pip install --force-reinstall dist/aurora_geointelligence_xai-0.2.0-py3-none-any.whl
aurora-geointelligence
```

O comando de inicialização abre a interface; ele não oferece uma CLI de análise por argumentos.

## Exemplo prático

1. Abra a interface e envie um GeoTIFF ou uma imagem PNG/JPEG.
2. Mantenha o índice espectral em “Nenhum” para imagens RGB comuns.
3. Escolha entre 2 e 8 grupos visuais e execute a análise.
4. Baixe o pacote e examine `analysis_report.json` e as imagens derivadas.

Exemplo de configuração espectral: para NDVI, informe A=NIR e B=vermelho; para NDWI, A=verde e B=SWIR. A aplicação não identifica essas bandas automaticamente.

## Arquitetura & Qualidade de Código

A arquitetura separa interface, orquestração, núcleo numérico e validação geoespacial. O fluxo obrigatório é CPU-first e não depende de GPU, PyTorch, TensorFlow ou serviços pagos.

- **Núcleo:** NumPy, Rasterio/GDAL e scikit-learn clássico.
- **Processamento:** GeoTIFF por janelas, amostragem determinística e preservação de georreferenciamento nas saídas compatíveis.
- **Rastreabilidade:** relatórios JSON com parâmetros, metadados disponíveis e hashes SHA-256.
- **Testes:** pytest com imagens e rasters sintéticos, sem chaves de API ou dados externos.
- **Qualidade:** Ruff, compilação sintática, matriz Python no GitHub Actions e relatório de cobertura publicado como artefato.
- **Segurança de dependências:** auditoria automatizada com pip-audit e relatório JSON como artefato. O job é temporariamente não bloqueante quando o índice de pacotes ainda não disponibiliza a versão corrigida indicada pelo aviso; findings continuam visíveis e exigem triagem. Não interprete esse job como ausência de vulnerabilidades.

O CI valida Python 3.10 e 3.11 em runners Ubuntu. Há uma limitação de segurança conhecida: Pillow 13 e versões corrigidas recentes de algumas dependências transitivas exigem Python 3.11 ou superior. Por isso a matriz Python 3.10 resolve versões anteriores de Pillow e filelock, para as quais o pip-audit registra advisories sem correção compatível com Python 3.10. Use Python 3.11 para processar imagens não confiáveis. A matriz 3.10 é mantida como verificação de compatibilidade legada, não como perfil recomendado para produção. A auditoria é publicada como artefato e permanece não bloqueante somente por essa limitação explícita. A execução em CI comprova compatibilidade técnica dos testes, não acurácia científica em dados ambientais reais.

## Estrutura

- `app.py`: interface Gradio.
- `src/aurora_geointelligence/`: núcleo numérico, validação e camada de serviços/segurança.
- `tests/`: testes unitários e de integração com dados sintéticos.
- `docs/`: arquitetura, governança de dados, segurança, limitações e protocolo de validação.
- `examples/`: material de demonstração.
- `assets/`: diagramas e imagens do projeto.

## Segurança, privacidade e limitações

- O processamento ocorre no processo da aplicação; não envie dados pessoais, sigilosos ou imagens sem autorização.
- Não há autenticação de usuários ou controle de acesso multiusuário implementado nesta interface.
- O agrupamento opera sobre cores do preview; não equivale a classificação de vegetação, água, uso do solo ou objetos.
- NDVI/MNDWI dependem da seleção correta de bandas, sensor e calibração; a semântica não é inferida.
- Relatórios rastreáveis não são cadeia de custódia criptográfica.
- Não há validação científica independente, benchmark anotado ou garantia de acurácia.
- Para dados sujeitos à LGPD, use dados anonimizados ou sintéticos, minimize retenção e estabeleça base legal e controles organizacionais antes de qualquer uso real.

## Benchmark de CPU e memória

Execute o benchmark reproduzível (cada tamanho roda em processo isolado):

```bash
python scripts/benchmark_streaming_geotiff.py
```

Por padrão, são gerados GeoTIFFs sintéticos de 512², 1024², 2048² e 4096² pixels. O leitor alinha janelas aos blocos nativos de GeoTIFF quando eles são compatíveis com o limite configurado, usando janelas regulares como fallback para rasters striped ou blocos maiores que o limite. O relatório registra tempo, pico de RSS do processo, bytes de entrada/saída, pixels válidos, tamanho de janela e SHA-256.

**Execução CI registrada em 05/12/2026:** 512²: 0,249 s / 233,59 MB; 1024²: 0,267 s / 251,79 MB; 2048²: 0,637 s / 285,66 MB; 4096²: 2,032 s / 444,39 MB. Ambiente: Python 3.11.18 em runner Linux hospedado pelo GitHub. Os dados são sintéticos e os valores de RSS incluem runtime e bibliotecas nativas. Estes números demonstram execução reproduzível do pipeline, não desempenho garantido em cenas reais ou em qualquer hardware. O registro completo, com hashes e tamanhos dos arquivos, está em [benchmark-results/ci-2026-12-05.json](benchmark-results/ci-2026-12-05.json).

## Dependências, lockfile e validação

As faixas compatíveis de Python 3.11 estão em `requirements.txt`. Gere `requirements.lock` com hashes em Python 3.11 usando o workflow [Resolve Python 3.11 dependency lock](.github/workflows/resolve-lockfile.yml) ou o procedimento em [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md). O Dockerfile prioriza esse lockfile quando ele estiver presente; enquanto não for gerado e versionado, usa `requirements.txt`. Não declaramos um lockfile gerado ou validado antes de executar a resolução e a suíte no ambiente-alvo.

A camada `services.py` coordena os módulos já existentes; `security.py` valida extensões, tamanho, URLs HTTPS/hosts e oferece redação opcional de metadados. Configure `AURORA_MAX_UPLOAD_MB` para limitar uploads e `AURORA_REDACT_REPORT_METADATA=1` para redigir campos identificadores nos relatórios. A validação DNS reduz SSRF, mas não substitui firewall/egress policy, autenticação ou revisão de segurança.

## Licença

Apache-2.0. Consulte [LICENSE](LICENSE).

## Responsável

Impulso Digital Soluções em IA · [GitHub](https://github.com/felipetjmg1-bit)


## Amostragem e validação independente

O repositório inclui `scripts/independent_validation.py` para preparar uma amostra probabilística estratificada por classe prevista, distribuída em blocos espaciais, e calcular métricas ponderadas por área após a interpretação independente. O comando `prepare` gera apenas pontos sem rótulos; o comando `evaluate` exige rótulos, fonte, data e intérprete. O script não fabrica referência nem usa MapBiomas como verdade de campo.

```bash
python scripts/independent_validation.py prepare prediction_mask.tif validation_sample.csv --block-size 256 --max-blocks-per-class 200 --seed 20261206
# Preencha o CSV com interpretação independente e proveniência completa.
python scripts/independent_validation.py evaluate validation_sample.csv validation_report.json --bootstrap-repeats 2000 --seed 20261206
```

O relatório fornece matriz de confusão ponderada por área, precisão, revocação, F1, IoU, acurácia global/balanceada e intervalos percentis de 95% por bootstrap estratificado de blocos. Consulte [protocolo de referência independente](docs/INDEPENDENT-REFERENCE-LABELING.md). A ferramenta de amostragem e avaliação está implementada; a validação científica de Brumadinho permanece pendente até existirem rótulos independentes auditáveis.

## Validação e desenvolvimento

- [Protocolo de avaliação científica e holdout espacial](docs/SCIENTIFIC-VALIDATION.md)
- [Protocolo de piloto ambiental com dados reais de Minas Gerais](docs/MINAS-GERAIS-PILOT.md)
- [Plano de validação e critérios de release](docs/VALIDATION-PLAN.md)
- [Workflow CPU CI](.github/workflows/ci.yml)


## Fluxo passo a passo

Consulte o [guia textual com as etapas do projeto](docs/PROCESSO-PASSO-A-PASSO.md). O infográfico acima resume visualmente o mesmo fluxo.


## Evidência de interface real

- [Workflow de execução e capturas com Playwright](.github/workflows/interface-evidence.yml)
- [Critérios e limites das evidências](docs/INTERFACE-EVIDENCE.md)


## Próxima evolução: GeoTIFFs maiores

GeoTIFFs agora seguem o pipeline Gradio de duas passagens: amostra limitada para ajuste do MiniBatchKMeans e inferência/escrita por janelas, sem carregar a cena inteira em um array NumPy. O pacote inclui máscara GeoTIFF georreferenciada e `analysis_report.json` com SHA-256, parâmetros, contagens e tempo. PNG/JPEG continuam no fluxo anterior. A capacidade ainda deve ser avaliada por benchmarks em diferentes dimensões e ambientes antes de qualquer promessa de desempenho.


## Validação supervisionada e espacial

O módulo opcional [model_validation.py](src/aurora_geointelligence/model_validation.py) oferece um baseline RandomForest CPU com separação por blocos espaciais, métricas por classe e diagnóstico de sensibilidade por permutação. Consulte [docs/SPATIAL_VALIDATION.md](docs/SPATIAL_VALIDATION.md). Ele exige amostras rotuladas confiáveis e não substitui modelos fundamentais de sensoriamento remoto.


## Primeiro backbone supervisionado CPU

O pacote inclui `RandomForestSpectralAdapter`, um backbone clássico real e treinável em CPU, baseado em scikit-learn. Ele recebe bandas explicitamente ordenadas, exige rótulos de referência fornecidos pelo operador e retorna um rótulo por pixel preservando a grade H × W. Não é um modelo pré-treinado nem um foundation model; não há checkpoint, pesos de terceiros ou download automático. O treinamento e a avaliação científica devem usar amostras de referência confiáveis e separação espacial independente. Consulte [docs/FOUNDATION-MODELS.md](docs/FOUNDATION-MODELS.md).

A escolha mantém o núcleo leve e instalável. Prithvi, SatMAE e Clay continuam como integrações futuras opcionais, condicionadas à revisão de licença, pesos, sensores, bandas e requisitos de memória.

## Adaptadores para modelos fundamentais geoespaciais

O contrato opcional de adaptadores está em [foundation_models.py](src/aurora_geointelligence/foundation_models.py), com política de integração em [FOUNDATION-MODELS.md](docs/FOUNDATION-MODELS.md). O registro inicia vazio: Prithvi, SatMAE e Clay **não estão integrados nesta versão**, e nenhum checkpoint é baixado automaticamente. A arquitetura mantém esses modelos como extensões opcionais, sem adicionar PyTorch/Transformers ao núcleo obrigatório.


## Evidências ambientais e análise multitemporal

O módulo [environmental_evidence.py](src/aurora_geointelligence/environmental_evidence.py) acrescenta inspeção de qualidade/proveniência raster, cálculo de diferença normalizada, classificação por limites configuráveis com sinalização de incerteza e detecção numérica de mudanças entre duas cenas GeoTIFF estritamente alinhadas. A detecção temporal produz rasters de diferença e máscara em processamento por janelas, além de relatório com hashes e estimativa de área somente em CRS projetado com unidade linear conhecida.

**Limite científico:** diferenças espectrais não provam degradação, desmatamento, melhoria ecológica nem causalidade. A aplicação não deve emitir decisões ambientais automáticas. Consulte [protocolo científico e governança de decisões](docs/ENVIRONMENTAL-DECISION-SUPPORT.md) antes de interpretar os resultados.


## Monitoramento de vegetação Sentinel-2

O fluxo `run_sentinel2_ndvi_change` calcula NDVI em duas datas com processamento por janelas, aplica a máscara SCL quando fornecida e exporta NDVI anterior/posterior, diferença, máscara de queda e relatório de proveniência. A interface Gradio já oferece esse fluxo. As entradas devem ser GeoTIFFs multibanda previamente preparados, co-registrados e na mesma grade. O resultado é um **sinal de queda do NDVI**, não uma classificação validada de desmatamento. Consulte [o protocolo de evidências ambientais](docs/ENVIRONMENTAL-DECISION-SUPPORT.md).


## Catálogo Sentinel-2 e validação MapBiomas

- Descoberta de cenas Sentinel-2 L2A pelo catálogo STAC público Earth Search, com filtro por área WGS84, datas e cobertura de nuvens. A interface aceita os links públicos dos assets B04/B08/SCL e monta um stack GeoTIFF multibanda por janelas, alinhando B08 por bilinear e SCL por vizinho mais próximo.
- Avaliação de uma máscara binária de alteração contra dois mapas anuais MapBiomas, com matriz de confusão, precisão, revocação, F1, IoU e acurácia global. Os códigos das classes florestais devem ser conferidos na legenda da coleção usada.
- Pré-visualização cartográfica PNG do delta NDVI, mantendo o GeoTIFF georreferenciado como produto principal.

A comparação MapBiomas exige rasters na mesma grade, CRS e transform. A transição floresta → não floresta é uma definição operacional baseada nos códigos fornecidos, não uma confirmação automática da causa ou data do desmatamento. A consulta STAC é descoberta de catálogo; a montagem dos pixels ocorre quando o operador fornece os links dos três assets da cena. Consulte [protocolo ambiental](docs/ENVIRONMENTAL-DECISION-SUPPORT.md) e [fonte oficial MapBiomas](https://brasil.mapbiomas.org/downloads/).


## Evidence register and release readiness

The project maintains an explicit distinction between software tests, synthetic engineering fixtures, processing of real satellite/cartographic inputs, map-to-map agreement and independent scientific validation. See [docs/EVIDENCE-REGISTER.md](docs/EVIDENCE-REGISTER.md) for the current evidence inventory, official data sources, interpretation limits and release gates.

A deterministic synthetic evidence workflow is available at .github/workflows/synthetic-engineering-evidence.yml. Its generated GeoTIFFs and reports are explicitly marked as synthetic and must never be cited as environmental observations or scientific accuracy results.

The Brumadinho 2024–2025 processing report is documented in [docs/BRUMADINHO-RESULTS-2024-2025.md](docs/BRUMADINHO-RESULTS-2024-2025.md). Those results are descriptive processing and cartographic comparisons. Independent reference labels and scientific accuracy estimates remain pending.

## Demonstração pública

A interface interativa Gradio será publicada em [Aurora GeoIntelligence XAI no Hugging Face Spaces](https://huggingface.co/spaces/Felipe2231/aurora-geointelligence-xai). A disponibilidade depende da conclusão do workflow de implantação e da inicialização do Space.

## Engenharia e manutenção

Consulte o [baseline de engenharia](docs/ENGINEERING_BASELINE.md) para maturidade observada, arquitetura verificável, plano de validação, segurança e critérios de release.

## Governança e manutenção

- [Baseline de engenharia](docs/ENGINEERING_BASELINE.md)
- [Como contribuir](CONTRIBUTING.md)
- [Política de segurança](SECURITY.md)
- [Histórico de alterações](CHANGELOG.md)
- [Como citar este projeto](CITATION.cff)
- [Pipeline de CI](.github/workflows/ci.yml)

A maturidade e as capacidades descritas devem corresponder ao código e às evidências disponíveis. Consulte o baseline antes de reproduzir, integrar ou divulgar resultados.


## Evolução CPU-first XAI e trilha de maturidade

**Tese executiva:** Geointeligência Explicável, Soberania de Dados e Eficiência CPU-First. O processamento foi projetado para execução local em CPU, com bandas configuráveis, proveniência SHA-256 e relatórios que tornam explícitos os limites das inferências. Os dados permanecem sob controle do operador; nenhum serviço GPU ou endpoint pago é requisito da camada mínima.

A camada adicional `src/aurora_xai/` oferece CLI para GeoTIFF multibanda com bandas explicitamente mapeadas, NDVI, NDWI (Green-NIR), NBR (NIR-SWIR2), agrupamento MiniBatchKMeans e relatório JSON com hashes SHA-256. Ela não substitui o pipeline histórico por janelas em `aurora_geointelligence`.

### Instalação e execução em três passos

```bash
# 1. Clone e entre no projeto
git clone https://github.com/felipetjmg1-bit/aurora-geointelligence-xai.git
cd aurora-geointelligence-xai

# 2. Instale a camada leve e CPU-first
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-aurora-xai.txt
export PYTHONPATH=src

# 3. Analise um GeoTIFF de cinco bandas (ordem padrão Red, Green, NIR, SWIR1, SWIR2)
python -m aurora_xai analyze --input cena.tif --output relatorio.json
```

Para outra ordem de bandas, use por exemplo `--bands red:3,green:2,nir:4,swir1:5,swir2:6`. Índices são 1-based. A CLI atual carrega cenas limitadas a 4 milhões de pixels para respeitar a memória; cenas maiores devem ser recortadas/reamostradas ou processadas pelo pipeline windowed já existente. O comando instalado após `pip install -e .` é `aurora-xai`.

### Maturidade técnica e evidências

| Dimensão | Evidência implementada | O que ainda falta para TRL 6 |
|---|---|---|
| Ingestão | Leitura GeoTIFF, CRS, bounds, resolução e bandas | Executar em cenas reais documentadas e verificar área/cobertura |
| Índices | NDVI, NDWI e NBR com proteção a denominador zero | Verificar calibração/reflectância e sensor |
| Clusterização | MiniBatchKMeans com seed fixa | Referência independente e métricas por classe |
| XAI | Estatísticas por cluster e contribuição descritiva de bandas | Validação da explicação com especialistas e ground truth |
| Proveniência | SHA-256 da entrada, configuração e conteúdo estável do relatório | Cadeia de custódia e retenção controlada |
| CI | Testes, lint, smoke CLI e esquema JSON em Python 3.11 | Evidência de execução em ambiente operacional relevante |
| Benchmark | Script 256², 512² e 1024² no hardware local | Executar e publicar resultados reais em hardware-alvo |
| Caso territorial | Harness para GeoTIFF fornecido pelo usuário e fixture sintética rotulada | Cena pública real, STAC/licença e validação independente |
| Container | Dockerfile CLI multi-stage separado | Build, medição real de tamanho e teste no dispositivo-alvo |

**Status honesto:** a camada de software e seus testes são implementados nesta branch. A fixture sintética não é observação de satélite. O harness inclui descoberta pública Sentinel-2 L2A via Earth Search STAC e leitura COG por HTTP range para uma AOI aproximada de Brumadinho; a execução online ainda precisa ser confirmada no ambiente de destino. Referência independente não está anexada. Portanto, o projeto não deve ser anunciado como TRL 6 concluído até fechar essas evidências.

Benchmark: `PYTHONPATH=src python benchmarks/run_cpu_bench.py`. O script mede o host real e grava `benchmarks/results.json` e `BENCHMARKS.md`. O valor de memória usa tracemalloc e pode não incluir todas as alocações nativas; para RSS do processo use medição adicional em host com psutil.

Caso territorial com cena pública: `PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac`. Fallback offline explicitamente sintético: acrescente `--allow-synthetic-fallback`. Para GeoTIFF local: passe `--input /caminho/cena.tif`. A AOI STAC é aproximada de Brumadinho e deve ter seus bounds/CRS conferidos antes de interpretação.
