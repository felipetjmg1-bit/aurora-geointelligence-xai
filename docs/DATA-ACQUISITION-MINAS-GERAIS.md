# Aquisição dos dados reais de Minas Gerais

## Fonte oficial pronta para uso

A IDE-Sisema/MG catalogou o recorte estadual do MapBiomas Coleção 11, série anual 1985–2025, 30 m, com buffer de 1 km. O metadado foi revisado em 01/09/2026 e informa distribuição em GeoTIFF, OGC WCS e WMS, licença CC BY 4.0 e referência SIRGAS 2000 (EPSG:4674).

- Metadado do dataset: https://idesisema.meioambiente.mg.gov.br/geonetwork/geonetwork/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca
- Geovisualizador: https://visualizador.idesisema.meioambiente.mg.gov.br/
- MapBiomas asset C11: `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3`
- Acesso oficial aos assets: https://brasil.mapbiomas.org/downloads/assets-no-google-earth-engine/

## Exportação inicial pelo Earth Engine

1. Abra https://code.earthengine.google.com/ e entre na conta Google.
2. Abra o arquivo [`gee/export_minas_gerais_mapbiomas_c11.js`](../gee/export_minas_gerais_mapbiomas_c11.js), copie o conteúdo e cole no Code Editor.
3. Clique em **Run**. Na aba **Tasks**, clique em **Run** nas tarefas de 2020 e 2025.
4. Os arquivos serão gravados no Google Drive, pasta `AURORA_MG_MAPBIOMAS_C11`.
5. Baixe os dois GeoTIFFs e coloque-os em `data/minas-gerais/raw/` ao executar o pipeline local.

**Importante:** o script usa GAUL 2015 somente como recorte operacional para facilitar a exportação. Esse limite não substitui o limite oficial IBGE 2025. O alinhamento/recorte definitivo deve usar a Malha Municipal Digital IBGE 2025 (UF 31), disponível em https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html.

## Alternativa estadual IDE-Sisema

O catálogo da IDE-Sisema informa que o recorte estadual já está disponível como GeoTIFF, WCS e WMS. No Geovisualizador, habilite a camada “Uso e Cobertura da Terra” e procure as camadas anuais de 2020 e 2025. Use a opção de consulta/baixa de camada e mantenha o arquivo original sem alterações.

A licença informada no metadado é CC BY 4.0. Atribuição mínima recomendada:

> Fonte: Projeto MapBiomas, Coleção 11, acessado via IDE-Sisema/MG. Dados e metadados sob CC BY 4.0. Recorte estadual e buffer conforme metadado IDE-Sisema. Alterações de recorte, reprojeção e alinhamento realizadas pelo Aurora GeoIntelligence XAI.

## Validação antes de rodar o Aurora

Para cada raster, registrar:
- arquivo original e SHA-256;
- banda/ano e legenda da Coleção 11;
- CRS, resolução, transformação afim, dimensões e NoData;
- origem, data de acesso e licença;
- método de recorte/reprojeção.

Não comparar diretamente mapas se grade, CRS ou legenda não forem compatíveis. Para categorias, usar vizinho mais próximo ao reprojetar. Nunca tratar os códigos de classe do MapBiomas como valores contínuos.

## Limite atual de execução

A conta do Google Earth Engine e o Google Drive são autenticados pelo usuário. O assistente não tem sessão nem autorização nesses serviços, portanto não consegue criar as tarefas, executar exports ou baixar os arquivos em nome do usuário. Nenhuma métrica real será publicada antes da obtenção e verificação dos GeoTIFFs.
