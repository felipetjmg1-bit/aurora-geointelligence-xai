# Protocolo de piloto ambiental em Minas Gerais

## Objetivo e estado

Este protocolo prepara uma avaliação regional reproduzível do Aurora GeoIntelligence XAI usando Sentinel-2 L2A e o produto oficial MapBiomas Minas Gerais. A inclusão deste protocolo não significa que cenas reais já foram baixadas, processadas ou validadas. O estudo só poderá produzir métricas depois da escolha da área de interesse (AOI), obtenção dos rasters e congelamento dos parâmetros.

## Fontes de dados

### Referência de cobertura e uso da terra

A IDE-Sisema mantém o registro **MapBiomas - Uso e cobertura da terra em MG (1985 a 2025)**, baseado na Coleção 11, com 41 camadas anuais, resolução de 30 m e recorte de Minas Gerais acrescido de buffer de 1 km. O registro informa revisão em 2026-09-01 e licença CC BY 4.0, com atribuição da fonte e indicação das alterações.

- Registro de metadados: https://idesisema.meioambiente.mg.gov.br/geonetwork/srv/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca
- Produto e legenda oficial MapBiomas: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/
- Asset público da Coleção 11 no Earth Engine: `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3`

O código da classe de floresta não deve ser presumido. Antes da avaliação, registrar a versão da legenda, os códigos incluídos e a definição operacional de transição floresta → não floresta.

### Observações Sentinel-2

A descoberta de cenas usa o catálogo STAC público Element84 Earth Search, coleção `sentinel-2-c1-l2a`. A busca retorna metadados e URLs de assets; isso não significa que os pixels foram baixados nem que a cena atende aos critérios de qualidade.

- Documentação da coleção e dos assets: https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md
- Endpoint STAC consultado pelo Aurora: https://earth-search.aws.element84.com/v1/search

Registrar para cada cena: ID, timestamp UTC, tile MGRS, cobertura de nuvens declarada, baseline de processamento, links dos assets, hashes dos arquivos efetivamente obtidos, escala/offset e máscara SCL inspecionada.

## Área piloto inicial: Brumadinho

- Município IBGE: 3109006.
- Limite municipal: malha municipal oficial do IBGE via API de Malhas, GeoJSON, qualidade intermediária.
- Área territorial de referência: 640,63 km² (IBGE, referência 2025).
- Script de descoberta: `scripts/discover_brumadinho_sentinel2.py`.
- Automação: `.github/workflows/brumadinho-data-discovery.yml`.
- Períodos iniciais para comparação sazonal: maio a outubro de 2024 e maio a outubro de 2025.
- Filtro inicial: cobertura de nuvens da cena inferior a 40%; é apenas triagem de cena, não mede nuvens sobre Brumadinho especificamente.
- O workflow gera um artefato JSON com IDs STAC, datas, tile MGRS, cobertura de nuvens e links de assets B04, B08 e SCL, quando disponíveis.

A descoberta é somente de metadados. A execução não baixa pixels, não calcula índices e não constitui resultado ambiental. Escolher cenas finais exige conferir cobertura efetiva da AOI, nuvens/sombras na própria área, co-registro e compatibilidade sazonal.

## Desenho do estudo

1. Definir e congelar um polígono de estudo pequeno e reproduzível, preferencialmente uma AOI de 5 a 25 km² para o primeiro ensaio.
2. Selecionar dois períodos de aquisição comparáveis em estação do ano, geometria de iluminação e condições atmosféricas. Não comparar épocas fenológicas incompatíveis.
3. Consultar cenas Sentinel-2 L2A com baixa cobertura de nuvens; revisar visualmente nuvens, sombras, haze, água, queimadas e mudanças sazonais.
4. Montar stacks B04/B08/SCL, preservando escalas e offsets, co-registrando na mesma grade. SCL categórico deve usar nearest-neighbour.
5. Calcular NDVI em cada data e o sinal de queda com parâmetros congelados antes de consultar os dados de referência.
6. Obter as camadas MapBiomas anuais correspondentes ao período de referência e recortar a mesma AOI. Guardar fonte, coleção, ano, legenda, licença e hashes.
7. Harmonizar a grade para avaliação. O Sentinel-2 usa bandas de 10 m e SCL de 20 m; MapBiomas cobertura usa 30 m. Definir previamente a regra de agregação do sinal Sentinel para 30 m, documentando-a e sem misturar reamostragem contínua e categórica.
8. Comparar a máscara congelada com a transição operacional MapBiomas floresta → não floresta. Calcular matriz de confusão, precisão, revocação, F1, IoU, acurácia, cobertura válida e intervalos por blocos espaciais.
9. Inspecionar erros de comissão e omissão em imagens de alta resolução disponíveis e, quando possível, obter revisão independente/observação de campo.
10. Publicar o relatório de evidências com parâmetros, limitações, versões, datas, hashes, grade, pixels ignorados e citação de dados.

## Limites de interpretação

MapBiomas é um produto de mapeamento anual derivado de Landsat e não é verdade de campo. Concordância com MapBiomas demonstra consistência entre produtos e definições operacionais, não prova de acurácia ecológica ou legal. Divergências podem resultar de resolução, legenda, datas, sazonalidade, nuvens, erros de classificação ou deslocamento espacial.

Uma queda de NDVI não é sinônimo de desmatamento. Pode refletir colheita, manejo, seca, fogo, fenologia, umidade, sombra, atmosfera ou erro de co-registro. Não usar o resultado isoladamente para fiscalização, sanção, licenciamento ou afirmações causais.

## Critérios mínimos para declarar resultado

- AOI e datas publicadas e reproduzíveis.
- Fontes e licenças verificadas; arquivos efetivamente utilizados com SHA-256.
- Grade, CRS, escala/offset, máscaras e regra de agregação documentadas.
- Parâmetros e limiares congelados antes da avaliação.
- Referência independente espacialmente separada, com legenda e limitações explicitadas.
- Métricas e intervalos de confiança, incluindo prevalência e cobertura válida.
- Revisão humana especializada e análise qualitativa dos erros.

Até que esses critérios sejam cumpridos, o resultado deve ser denominado **piloto de evidência geoespacial**, não validação científica independente do produto.
