# Protocolo de avaliação científica do Aurora GeoIntelligence

## Estado real da evidência

O projeto possui testes automatizados de software, benchmarks sintéticos de CPU/memória, processamento de dados reais Sentinel-2/MapBiomas em Brumadinho e infraestrutura para amostragem e avaliação independente. Isso não comprova, por si só, acurácia científica, generalização geográfica ou adequação para decisões ambientais.

**Status atual:** evidência de engenharia e processamento geoespacial reproduzível. A rotina de amostragem independente foi implementada, mas ainda não existem rótulos de referência independentes interpretados para o piloto de Brumadinho. Não há métricas de acurácia do Aurora a declarar.

## Distinções obrigatórias

- **Teste de software:** verifica que funções e interfaces se comportam conforme especificado.
- **Processamento real:** comprova que o pipeline leu e transformou dados reais com parâmetros rastreáveis.
- **Comparação com MapBiomas:** caracteriza concordância/transições entre produtos cartográficos; MapBiomas não é verdade de campo independente para avaliar o próprio MapBiomas.
- **Validação independente:** compara uma predição congelada com rótulos interpretados a partir de evidência independente, temporalmente adequada e auditável.
- **Generalização:** exige avaliação externa em períodos e áreas não usados no desenvolvimento.

## Ferramenta de amostragem independente

O script `scripts/independent_validation.py` possui dois comandos:

1. `prepare`: cria amostra espacial probabilística estratificada pela classe prevista, com pontos distribuídos por blocos, pesos de expansão, seed, hash SHA-256 e sidecar de desenho. Não cria rótulos.
2. `evaluate`: depois da interpretação independente, calcula matriz de confusão ponderada por área, precisão do usuário, revocação/produtor, F1, IoU, acurácia global e balanceada, além de intervalos de 95% por bootstrap estratificado de blocos.

Consulte [INDEPENDENT-REFERENCE-LABELING.md](INDEPENDENT-REFERENCE-LABELING.md) para definição do alvo, congelamento da predição, fontes de referência, preenchimento do CSV, interpretação dupla, execução e critérios de publicação.

## Avaliação espacial existente

A função `evaluate_change_spatial_holdout` em `src/aurora_geointelligence/environmental_validation.py` permite uma avaliação raster a raster com holdout espacial determinístico e bootstrap por blocos. Ela exige três GeoTIFFs alinhados e uma máscara binária congelada.

Esta função é uma rotina de avaliação, não prova de independência. Se os rasters de referência forem MapBiomas, o resultado mede concordância com MapBiomas e deve ser descrito assim. Não usar a expressão “verdade de campo” nem “validação independente” nesse cenário.

## Requisitos de referência

- Evidência de resolução e data adequadas ao objeto e ao período avaliado: ortofoto, imagem orbital de alta resolução licenciada ou observação de campo.
- Proveniência completa: fornecedor, identificador da cena, data, resolução, licença, intérprete e método.
- Interpretação independente do produto testado, preferencialmente por dois analistas com adjudicação de divergências.
- Rótulos incertos registrados como U e não convertidos arbitrariamente em 0 ou 1.
- Amostra probabilística, pesos de inclusão e análise compatível com o desenho.
- Congelamento prévio da predição, parâmetros e limiar; qualquer ajuste exige um novo conjunto de teste.
- Intervalos de confiança, prevalência, amostras excluídas, erros de comissão e omissão, co-registro e incerteza documentados.

## O que falta especificamente em Brumadinho

1. Definir qual produto será validado: uma máscara binária do Aurora ou o mapa de transições MapBiomas como produto externo de comparação.
2. Para uma máscara Aurora, estabelecer o evento-alvo, algoritmo e limiar antes de consultar as referências. O atual delta NDVI descritivo não é uma máscara de desmatamento validada.
3. Obter imagem de referência independente com licença e datas adequadas ou observações de campo.
4. Gerar a amostra a partir do raster de predição congelado com o script novo.
5. Interpretar e adjudicar cada ponto; registrar a evidência e confiança.
6. Executar a avaliação, revisar a incerteza e obter revisão técnica externa.
7. Repetir em outra janela temporal e outra área para avaliar generalização.

O Aurora ainda não possui uma máscara de detecção binária própria e um conjunto de referência independente rotulado para este piloto. Portanto, não é possível calcular métricas científicas reais agora sem inventar dados ou mudar a pergunta de pesquisa.

## Referências de boas práticas

- CEOS WGCV Land Product Validation, *Land Cover and Change Map Accuracy Assessment and Area Estimation Good Practices Protocol*, v1.1 (2025): https://lpvs.gsfc.nasa.gov/PDF/CEOS_WGCV_LPV_Land_Cover_protocol_Sept2025_V1.pdf
- Olofsson et al. (2014), *Good practices for estimating area and assessing accuracy of land change*, Remote Sensing of Environment 148, 42–57. DOI: 10.1016/j.rse.2014.02.015.
- MapBiomas, estratégia de validação e análise de acurácia: https://brasil.mapbiomas.org/iniciativas-e-produtos/metodologia-mapbiomas/analise-de-acuracia/

## Linguagem pública permitida

Descrever como “plataforma CPU-first de análise geoespacial e produção de evidências rastreáveis, com processamento real de Sentinel-2 e MapBiomas no piloto de Brumadinho; protocolo de validação independente implementado, com interpretação de amostras e validação externa pendentes”.

Não anunciar “acurácia comprovada cientificamente”, “detecção validada de desmatamento” ou aptidão para decisões ambientais automáticas até a conclusão e revisão do estudo.
