# Protocolo de referência independente e amostragem espacial

## Objetivo e escopo

Este protocolo permite avaliar uma máscara binária congelada (0 = ausência do evento-alvo; 1 = presença do evento-alvo) usando amostras interpretadas a partir de evidência independente. Ele foi preparado para o piloto de Brumadinho, mas não gera rótulos, não escolhe limiares e não transforma mapas MapBiomas em verdade de campo.

**Estado atual:** infraestrutura de amostragem e avaliação implementada; nenhuma amostra independente foi interpretada ou aprovada para este piloto. Portanto, não há acurácia científica do Aurora a declarar.

## 1. Definir o produto antes da amostragem

Antes de executar a amostragem, publicar e congelar em um manifesto versionado:

- pergunta de pesquisa e definição operacional do evento;
- polígono e período temporal exatos;
- sensor, bandas, resolução, correções, máscaras e regras de co-registro;
- algoritmo, parâmetros e limiar de decisão;
- unidade mínima de mapeamento e regra para pixels mistos;
- raster binário final e seu SHA-256;
- versão do código, dependências, seed e data de congelamento.

Não ajustar limiar, máscara, bandas ou parâmetros depois de examinar os rótulos do conjunto de teste. Se houver ajuste, criar novo conjunto de teste independente.

**Importante para Brumadinho:** os produtos atuais são NDVI multitemporal e transições cartográficas MapBiomas. Ainda não há uma máscara binária própria do Aurora com definição operacional e limiar congelados. A transição MapBiomas 3→30 ou 4→30 pode ser avaliada como mapa temático de referência/objeto de estudo, mas não deve ser descrita como previsão produzida pelo Aurora.

## 2. Gerar amostra espacial probabilística

O script `scripts/independent_validation.py` seleciona pontos sem rótulos:

```bash
python scripts/independent_validation.py prepare   prediction_mask.tif validation_sample.csv   --band 1 --block-size 256 --max-blocks-per-class 200 --seed 20261206
```

Requisitos do raster:
- uma banda com valores 0, 1 e NoData;
- CRS projetado com unidade métrica;
- máscara congelada antes de abrir a referência independente.

O desenho é estratificado pela classe prevista e distribuído espacialmente por blocos. Em cada bloco selecionado e classe prevista, um pixel é sorteado uniformemente. O peso de expansão é:

`w = N_hb × B_h / k_h`

onde `N_hb` é a população de pixels da classe no bloco, `B_h` é o número de blocos elegíveis daquela classe e `k_h` é o número de blocos amostrados. O arquivo `.design.json` registra hash do raster, grade, seed, população, seleção e pesos.

A amostra é probabilística sob o desenho implementado, mas a adequação do tamanho amostral deve ser avaliada para a prevalência, precisão desejada e variabilidade do caso. O padrão de 200 blocos por classe é ponto de partida operacional, não garantia automática de poder estatístico. Classes raras com poucos blocos devem ser relatadas como limitação.

## 3. Interpretar independentemente

Cada linha do CSV deve ser rotulada por pessoa treinada, usando evidência de referência:

- imagem aérea/ortofoto ou imagem orbital de resolução espacial adequada ao objeto e à unidade mínima;
- data temporal próxima ao período avaliado, ou série temporal que permita determinar o estado antes/depois;
- licença, fornecedor, identificador da cena, data de aquisição e resolução documentados;
- observações de campo georreferenciadas, quando disponíveis;
- interpretação independente do mapa que está sendo avaliado.

Não usar o próprio MapBiomas, a máscara do Aurora ou uma camada derivada deles para preencher `reference_label`. O MapBiomas pode ser comparador/baseline, não rótulo independente para avaliar o próprio MapBiomas.

Preencha:
- `reference_label`: 1 = evento presente; 0 = evento ausente; U = incerto/não interpretável;
- `reference_confidence`: high ou medium para rótulos utilizáveis; low deve ser marcado U;
- `reference_source`: fonte, produto, cena/identificador e licença;
- `reference_date_before` e `reference_date_after`: datas ISO (YYYY-MM-DD) da evidência antes/depois; a data posterior deve ser maior;
- `interpreter`: código/nome do intérprete;
- `notes`: justificativa, ambiguidade, mistura de classes, nuvem/sombra ou outro problema.

Recomenda-se dupla interpretação independente e adjudicação por terceiro especialista em amostra estratificada, especialmente para eventos raros ou bordas. Registrar desacordos, não apenas o rótulo final. Remover coordenadas pessoais e dados sensíveis dos arquivos públicos.

## 4. Calcular métricas

Após preencher todos os rótulos, executar:

```bash
python scripts/independent_validation.py evaluate   validation_sample.csv validation_report.json   --bootstrap-repeats 2000 --seed 20261206
```

O relatório contém matriz de confusão ponderada por área, precisão do usuário, revocação/produtor, F1, IoU, acurácia global, acurácia balanceada e intervalos percentis de 95% por bootstrap estratificado de blocos. Amostras incertas são excluídas do estimador primário e contabilizadas; alta taxa de incerteza pode causar viés e exige investigação.

Não interpretar intervalos estreitos como prova de ausência de viés. Bootstrap não corrige referência errada, viés de cobertura, classificação temporal inadequada, co-registro ruim ou desenho amostral violado. Reportar sempre número de blocos, amostras válidas, amostras incertas, pesos, prevalência e limitações.

## 5. Critérios mínimos para alegação científica

Antes de usar “validado” em qualquer escopo:

1. produto, alvo e limiar congelados com hash e data;
2. referência independente temporalmente adequada, licenciada e auditável;
3. amostra probabilística e pesos coerentes com o desenho;
4. dupla interpretação e adjudicação documentadas;
5. métricas por classe, matriz ponderada, intervalos de confiança e prevalência;
6. análise de erro de comissão/omissão, sensibilidade, incerteza e co-registro;
7. teste externo em outra janela temporal e, para alegar generalização, outra área geográfica;
8. revisão por especialista independente e publicação do protocolo e dos artefatos.

Para decisões públicas, fiscalização, sanção ou licenciamento, esta validação técnica não substitui autoridade competente, vistoria, perícia ou devido processo.

## Referências metodológicas

- CEOS WGCV Land Product Validation, *Land Cover and Change Map Accuracy Assessment and Area Estimation Good Practices Protocol*, v1.1 (2025): https://lpvs.gsfc.nasa.gov/PDF/CEOS_WGCV_LPV_Land_Cover_protocol_Sept2025_V1.pdf
- Olofsson et al. (2014), *Good practices for estimating area and assessing accuracy of land change*, Remote Sensing of Environment 148, 42–57. DOI: 10.1016/j.rse.2014.02.015.
- MapBiomas, estratégia de validação e análise de acurácia: https://brasil.mapbiomas.org/iniciativas-e-produtos/metodologia-mapbiomas/analise-de-acuracia/

## Linguagem pública permitida neste estágio

“Plataforma CPU-first de análise geoespacial e produção de evidências rastreáveis, com processamento real de Sentinel-2 e MapBiomas no piloto de Brumadinho. O protocolo de validação independente está implementado; a interpretação das amostras e a validação externa ainda estão pendentes.”

Não publicar métricas de desempenho do Aurora até que o relatório independente seja produzido e revisado.


## Fonte pública candidata para Brumadinho: INPE CBERS-4A/WPM

O catálogo do INPE disponibiliza a coleção STAC pública `CB4A-WPM-L4-DN-1` (CBERS-4A/WPM Level-4-DN). O produto L4 é ortorretificado; inclui banda pancromática de 2 m e bandas multiespectrais de 8 m, com licença CC BY 4.0 indicada na coleção. É uma fonte candidata de interpretação visual independente do Sentinel-2 e do MapBiomas, desde que as cenas realmente cubram os pontos selecionados e tenham datas adequadas.

- Página técnica INPE: https://data.inpe.br/dados/cbers-4a/
- Coleção STAC L4: https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L4-DN-1
- Catálogo de imagens: https://www.dgi.inpe.br/catalogo/explore
- Coleção STAC L2 (não ortorretificada como L4): https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-L2-DN-1

**Não foi confirmada ainda a disponibilidade de cenas CBERS-4A/WPM sobre todos os pontos amostrais de Brumadinho em datas específicas de 2024 e 2025.** Antes da interpretação, consultar o STAC por interseção espacial e intervalo temporal, verificar cobertura, nuvens, qualidade geométrica, licença e datas. Não substituir lacunas temporais por imagens de datas muito distantes sem registrar a limitação. A banda PAN de 2 m pode apoiar interpretação de feições; as bandas multiespectrais são 8 m e não devem ser descritas como 2 m.

## Integridade do desenho amostral (fingerprint)

A partir do schema 1.1.0, o sidecar `.design.json` registra `sample_design_sha256`, calculado sobre os campos imutáveis da seleção: ID, classe prevista, linha/coluna, coordenadas, CRS, bloco, população por bloco, número de blocos e peso de expansão.

O comando `evaluate` recalcula esse fingerprint antes das métricas. Assim, é possível preencher ou corrigir os campos de interpretação (rótulo, confiança, fonte, datas, intérprete e notas), mas alterações em coordenadas, classes, blocos ou pesos interrompem a avaliação.

Esse controle detecta alterações acidentais ou não documentadas no CSV em relação ao sidecar. **Não é assinatura digital nem prova de autoria**: CSV e sidecar ainda precisam ser preservados em armazenamento confiável, com controle de acesso e atestação/assinatura externa para cadeia de custódia forte.
