# Piloto ambiental em Minas Gerais: Brumadinho

## Estado atual

O piloto municipal de Brumadinho (IBGE 3109006) já passou da fase de descoberta de metadados: o workflow baixou e processou pixels reais Sentinel-2 L2A e MapBiomas 2024/2025, gerando GeoTIFFs, CSVs, hashes e relatório JSON.

- Processamento principal: [workflow 47644115628](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47644115628).
- Cruzamento exploratório NDVI × transições MapBiomas: [workflow 47644352720](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/47644352720).
- Relatório de resultados, cenas, métricas e limitações: [BRUMADINHO-RESULTS-2024-2025.md](BRUMADINHO-RESULTS-2024-2025.md).
- Script reprodutível: `scripts/process_brumadinho_pilot.py`.
- Workflow: `.github/workflows/brumadinho-real-data-processing.yml`.

**Classificação do estado:** piloto de evidência geoespacial reproduzível com dados reais. Ainda não é validação científica independente nem produto homologado para fiscalização ou decisão regulatória.

## Fontes e proveniência

1. **Sentinel-2 L2A Collection 1:** catálogo STAC público Element84 Earth Search, coleção `sentinel-2-c1-l2a`, assets COG B04, B08 e SCL. A seleção final considera cobertura válida SCL medida dentro do polígono municipal, proximidade sazonal e metadado de nuvens.
   - Documentação: https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md
   - STAC: https://earth-search.aws.element84.com/v1/search
2. **Limite municipal:** API de Malhas do IBGE, município 3109006, GeoJSON.
3. **MapBiomas Minas Gerais:** Coleção 11, camadas anuais 2024 e 2025 obtidas pelo WCS da IDE-Sisema.
   - Metadados: https://idesisema.meioambiente.mg.gov.br/geonetwork/srv/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca
   - Serviço OGC: https://geoserver.meioambiente.mg.gov.br/ows
   - Visualizador: https://visualizador.idesisema.meioambiente.mg.gov.br/
   - Legenda e produto: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/

## Método implementado

- Sentinel-2: leitura dos COGs por janelas, aplicação de escala/offset dos próprios assets B04/B08, alinhamento de SCL por vizinho mais próximo e máscara SCL das classes 4 e 5.
- NDVI: calculado por tile em 10 m, com máscara municipal, valores finitos, denominador de reflectância acima de 0,02 e intervalo físico [-1, 1].
- Seleção de cenas: pré-varredura de até oito candidatos por tile/ano, ordenada por cobertura de nuvens de catálogo; escolha do par por maior fração SCL válida na área municipal, depois menor diferença de dia do ano e menor cobertura de nuvens.
- MapBiomas: comparação categórica 2024→2025 em EPSG:32723, grade de 30 m, nearest-neighbour, mantendo os códigos originais.
- Cruzamento exploratório: agregação média do delta NDVI de 10 m para a grade de transições MapBiomas de 30 m; estatísticas separadas por tile e transição. Não se somam resultados entre tiles por possível sobreposição.

## Resultados já obtidos

Os números completos e as ressalvas estão no relatório vinculado acima. Entre os resultados do processamento MapBiomas estão 710.324 pixels categóricos municipais válidos (aprox. 63.929,16 ha na grade usada), 85 transições cartográficas e duas transições prioritárias:
- Formação Florestal (classe 3) → Mineração (classe 30): 588 pixels, aprox. 52,92 ha.
- Formação Savânica (classe 4) → Mineração (classe 30): 114 pixels, aprox. 10,26 ha.

Esses valores são diferenças entre mapas anuais. Não equivalem a desmatamento confirmado, expansão minerária verificada em campo ou atribuição causal. A análise Sentinel-2 por tile também mostra diferenças NDVI positivas em vários grupos, reforçando que NDVI isolado não pode ser usado para confirmar ou negar mudança de uso do solo.

## Lacunas científicas ainda abertas

1. **Inspeção visual especializada:** revisar cenas e máscaras quanto a nuvens, sombras, haze, água, fogo, saturação, bordas e artefatos.
2. **Harmonização temporal:** construir séries multitemporais com janelas fenológicas comparáveis, em vez de depender apenas de dois anos e uma cena por ano.
3. **Co-registro:** quantificar deslocamento entre bandas/cenas e referência; rejeitar pares fora de tolerância definida previamente.
4. **Referência independente:** obter polígonos revisados por especialistas, imagens de maior resolução autorizadas ou observações de campo. MapBiomas não pode ser tratado como verdade de campo.
5. **Protocolo congelado:** definir previamente AOI, classes-alvo, limiar, unidade mínima de mapeamento, regra de agregação e tratamento de pixels mistos.
6. **Amostragem espacial:** separar treino/ajuste e teste por blocos espaciais independentes, reduzindo vazamento espacial.
7. **Métricas:** só depois de obter referência independente, calcular matriz de confusão, precisão, recall, F1, IoU, acurácia balanceada, prevalência e intervalos de confiança por bloco.
8. **Auditoria de incerteza:** registrar pixels nodata, cobertura válida, incerteza por classe, sensibilidade a parâmetros e erros de comissão/omissão.
9. **Revisão externa:** submeter protocolo, dados, código e resultados a revisão de especialista em sensoriamento remoto/ecologia.

## Critérios para elevar o status

O piloto só poderá ser chamado de validado em um escopo definido depois de: (a) referência independente documentada; (b) protocolo e limiares congelados antes do teste; (c) avaliação espacialmente independente; (d) métricas com incerteza; (e) revisão técnica externa; e (f) publicação de dados, versões, hashes, licenças e limitações.

Até lá, o Aurora deve ser apresentado como ferramenta de triagem e apoio à interpretação humana. Não usar suas saídas isoladamente para fiscalização, sanção, licenciamento, autuação ou afirmações públicas de causalidade.


## Preparação da validação independente

O repositório agora inclui `scripts/independent_validation.py` e o protocolo [INDEPENDENT-REFERENCE-LABELING.md](INDEPENDENT-REFERENCE-LABELING.md). A ferramenta gera uma amostra probabilística espacial sem rótulos e, após interpretação independente, calcula métricas ponderadas por área e intervalos de confiança.

**Não executar a avaliação com o próprio MapBiomas como verdade de referência.** Para validar o MapBiomas, os pontos precisam ser interpretados por fonte independente; para validar um algoritmo Aurora, é necessário primeiro definir e congelar uma máscara binária própria. O delta NDVI atual é descritivo e não define, por si só, um evento binário de desmatamento.

**Pendência não automatizável:** aquisição/licenciamento de imagens de referência adequadas ou dados de campo e interpretação por especialistas. Até essa etapa, não existem métricas científicas independentes do piloto.
