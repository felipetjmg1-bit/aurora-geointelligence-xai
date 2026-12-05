# Estudo de referência Aurora GeoIntelligence: Minas Gerais

**Identificador:** `aurora-mg-001`  
**Estado:** protocolo definido; aquisição e execução com dados reais pendentes.  
**Escopo:** cobertura e uso da terra, mudanças entre anos e avaliação de concordância por classe, bioma e município.

## 1. Objetivo

Avaliar de forma reproduzível o comportamento do Aurora GeoIntelligence XAI em Minas Gerais, sem extrapolar resultados de dados sintéticos para desempenho ambiental real. O estudo cobre o estado inteiro e estratifica resultados pelos biomas presentes, municípios e classes do produto de referência.

## 2. Referência cartográfica principal

Usar o MapBiomas Brasil, Cobertura e Uso da Terra, Coleção 11, resolução de 30 m e série histórica de 1985 a 2025. A coleção foi publicada em 12 de agosto de 2026.

- Produto e método: https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/
- Downloads e assets: https://brasil.mapbiomas.org/downloads/
- Plataforma: https://plataforma.brasil.mapbiomas.org/\n- Asset GEE: `projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3`\n- Registro estadual IDE-Sisema/MG: https://idesisema.meioambiente.mg.gov.br/geonetwork/geonetwork/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca

A série de referência inicial será 1985, 2000, 2010, 2020 e 2025. A seleção desses marcos serve para auditoria histórica e não substitui a análise anual quando necessária. Antes de comparar mapas, confirmar a legenda e a versão exatas, alinhamento, CRS, resolução, NoData e máscaras.

**Acesso estadual identificado:** a IDE-Sisema/MG cataloga o recorte estadual da Coleção 11 (1985–2025), com buffer de 1 km, nos formatos GeoTIFF, OGC WCS e WMS, sob CC BY 4.0 e CRS SIRGAS 2000 (EPSG:4674). O registro foi revisado em 01/09/2026. Essa fonte oferece uma rota prática de aquisição estadual; registrar o arquivo/endpoint e validar metadados antes do uso. Também está disponível o asset público oficial no Google Earth Engine. Não usar arquivos de terceiros como se fossem produto oficial.

## 3. Limites e unidades de análise

Usar a Malha Municipal Digital do IBGE, edição 2025, em SIRGAS 2000, para recortar a área estadual e agregar resultados por município. Guardar a versão e o hash dos arquivos vetoriais.

Fonte: https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html

A análise será estratificada por bioma, município, classe e ano. A classificação de biomas deve vir de uma camada oficial com versão e licença registradas, não de inferência visual do algoritmo.

## 4. Fontes complementares

- **INPE / TerraBrasilis / PRODES Cerrado:** usar apenas como fonte complementar de corroboração de desmatamento no domínio do Cerrado. Não representa toda a cobertura e uso da terra de Minas Gerais e não deve ser tratada como rótulo de referência para Mata Atlântica ou Caatinga. https://terrabrasilis.dpi.inpe.br/geonetwork/srv/search?format=GeoPackage
- **IDE-Sisema/MG:** camadas estaduais de contexto e comparação. Registrar a versão, data, escala, licença e finalidade de cada camada. https://visualizador.idesisema.meioambiente.mg.gov.br/

## 5. Desenho de avaliação

1. Obter e arquivar os mapas de referência e imagens de observação correspondentes.
2. Criar inventário de cenas com datas, sensor, bandas, escalas/offsets, CRS, resolução, nuvens e NoData.
3. Fixar previamente versão do código, parâmetros, sementes e regras de pré-processamento.
4. Separar áreas de calibração e teste por blocos espaciais; não dividir pixels vizinhos aleatoriamente.
5. Ajustar qualquer associação entre clusters e classes somente na área de calibração.
6. Avaliar na área de teste sem reajustar o modelo nem o mapeamento cluster-classe.
7. Repetir a análise por bioma e apresentar resultados por classe e município com suporte suficiente.
8. Executar análise de sensibilidade para resolução, tamanho de bloco, buffer, nuvens, NoData e desbalanceamento de classes.
9. Arquivar relatórios, matrizes, mapas de erro, hashes, parâmetros e ambiente.

### Métricas obrigatórias

- Matriz de confusão.
- Precisão, revocação e F1 por classe.
- F1 macro e suporte por classe.
- IoU por classe.
- Acurácia global, acompanhada de prevalência e limitações.
- Cobertura de pixels válidos e fração NoData.
- Erros de comissão e omissão.
- Intervalos de confiança de 95% por bootstrap de blocos espaciais.

Métricas devem ser reportadas separadamente por bioma. Uma média estadual isolada pode esconder desempenho baixo em um bioma ou classe rara.

## 6. Critérios para declarar resultados

O estudo só poderá ser descrito como avaliação com dados reais após os arquivos de entrada e referência terem sido obtidos, versionados, alinhados e processados com logs reproduzíveis. A concordância com MapBiomas deve ser chamada de **concordância com referência cartográfica**, não de acurácia absoluta ou verdade de campo.

Uma alegação de validação científica independente exige referência independente adequada, desenho amostral representativo, revisão externa e, quando a decisão exigir, validação de campo. O MapBiomas também tem incerteza e não substitui observações de campo.

Não inferir causalidade, degradação ecológica, poluentes químicos ou risco ambiental completo apenas a partir de mapas de cobertura e uso da terra.

## 7. Estado atual e próximo marco

- [x] Área de estudo definida: Minas Gerais.
- [x] Produto cartográfico principal e período definidos.
- [x] Fontes oficiais de limites e corroboração identificadas.
- [x] Protocolo de estratificação e métricas definido.
- [ ] Aquisição dos GeoTIFFs/ativos oficiais e metadados.
- [ ] Congelamento do pipeline para a avaliação.
- [ ] Execução por bioma e município.
- [ ] Revisão independente dos resultados.

A configuração legível por máquina está em [`study-areas/minas-gerais.yaml`](../study-areas/minas-gerais.yaml).
