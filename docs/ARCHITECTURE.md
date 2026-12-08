# Architecture / Arquitetura

## Português

O Aurora GeoIntelligence XAI é uma aplicação CPU-first composta por quatro camadas:

1. **Interface:** `app.py` apresenta a interface Gradio e encaminha callbacks. O
   comando instalado `aurora-geointelligence` inicia a mesma aplicação.
2. **Serviços e segurança:** `services.py` normaliza parâmetros do formulário,
   valida uploads, coordena operações, sanitiza relatórios quando configurado e
   gerencia artefatos temporários.
3. **Núcleo geoespacial:** `core.py`, `streaming_analysis.py`,
   `environmental_evidence.py`, `environmental_validation.py`,
   `data_catalog.py` e `sentinel2_ingest.py` executam leitura, processamento
   por janelas, índices espectrais explicitamente configurados, análise
   multitemporal, descoberta STAC e avaliação contra referências cartográficas.
4. **Modelos:** o agrupamento visual MiniBatchKMeans é o baseline não
   supervisionado padrão. O contrato plugável está em
   `foundation_models.py`; o primeiro adaptador concreto é
   `RandomForestSpectralAdapter`, um classificador supervisionado scikit-learn
   treinado localmente com rótulos fornecidos pelo operador.

O fluxo padrão da interface usa a opção `Nenhum` para não calcular índice
espectral. Esse valor é normalizado para ausência de índice antes de chamar o
núcleo. NDVI/MNDWI só são executados quando selecionados explicitamente e
quando as duas bandas são informadas. Parâmetros numéricos são validados como
inteiros finitos antes do processamento.

### Fluxo GeoTIFF

GeoTIFFs de maior dimensão usam leitura e escrita por janelas. A amostragem
limitada e determinística alimenta o ajuste do MiniBatchKMeans; depois, a
inferência e a gravação da máscara ocorrem por janelas. A saída mantém
georreferenciamento compatível e registra parâmetros, contagens e SHA-256 no
relatório. PNG/JPEG seguem o caminho de imagem em memória limitado por
tamanho e número de pixels.

### Contrato de modelos

`ModelInput` declara matriz H × W × C, sensor e ordem de bandas. Adaptadores
declaram metadados e retornam uma saída numérica finita que preserva H × W.
O RandomForest é um baseline supervisionado treinável, não um modelo
pré-treinado de observação da Terra. A execução exige rótulos de referência e
avaliação espacial independente antes de qualquer interpretação temática.
Prithvi, SatMAE e Clay não estão integrados nesta versão.

### Distribuição e execução

O projeto possui metadados PEP 517/621 em `pyproject.toml`, descoberta de
pacotes em `src/` e comando de inicialização instalado. O Docker permanece
suportado. Consulte [INSTALLATION.md](INSTALLATION.md) e
[REPRODUCIBILITY.md](REPRODUCIBILITY.md).

### Limites e governança

- MiniBatchKMeans agrupa cores/valores do preview; não classifica semanticamente
  cobertura da terra.
- NDVI/MNDWI dependem da seleção correta de bandas, sensor, escala e calibração.
- Diferenças temporais não comprovam causalidade ou desmatamento.
- MapBiomas é referência cartográfica para concordância, não verdade de campo.
- O RandomForest depende de rótulos confiáveis e desenho amostral; não há
  alegação de acurácia sem avaliação independente.
- Relatórios com hashes apoiam rastreabilidade, mas não constituem cadeia de
  custódia criptográfica.
- A interface local não implementa autenticação multiusuário.

## English

Aurora is a CPU-first application with four layers: Gradio interface, validated
service orchestration, windowed geospatial processing, and explicit model
adapters. The default visual baseline is MiniBatchKMeans. The first concrete
supervised adapter is a locally trained scikit-learn RandomForest, not a
pretrained geospatial foundation model. Sentinel-2 spectral indices require
explicit band selection. GeoTIFF processing uses windowed I/O and auditable
reports. See the Portuguese sections above for installation, validation, and
scientific limitations.

## Diagram

![Architecture diagram](../assets/architecture-diagram.png)

Source: [architecture.mmd](../assets/architecture.mmd).
