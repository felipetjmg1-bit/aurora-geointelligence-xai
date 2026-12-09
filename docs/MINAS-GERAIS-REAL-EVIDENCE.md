# Evidência ambiental real: Minas Gerais

O pipeline compara dois GeoTIFFs MapBiomas Coleção 11 (por padrão 2020 e 2025) e gera área por classe, matriz de transição em hectares, área alterada, contagem de pixels, metadados da grade e SHA-256 dos arquivos de entrada.

Fonte: IDE-Sisema cataloga a série MapBiomas C11 para Minas Gerais, 1985–2025, 30 m, GeoTIFF/WCS/WMS, EPSG:4674 e licença CC BY 4.0:
https://idesisema.meioambiente.mg.gov.br/geonetwork/geonetwork/api/records/bb27f72b-2a30-45c0-9b04-2d3a8a32f0ca

Execução:
\`\`\`bash
python scripts/analyze_minas_gerais_change.py --year-a 2020 --year-b 2025 --raster-a data/minas-gerais/raw/mapbiomas_mg_c11_2020.tif --raster-b data/minas-gerais/raw/mapbiomas_mg_c11_2025.tif --output evidence/minas-gerais
\`\`\`

Saídas: environmental_evidence_report.json, class_area_ha.csv e transitions_ha.csv. O raster B é alinhado à grade A com vizinho mais próximo, apropriado para classes categóricas. A área de pixel é ponderada geodesicamente quando o CRS é geográfico.

Limites: o relatório mede mudança entre mapas de referência. Não mede acurácia do Aurora, não comprova causalidade e não equivale a vistoria de campo. MapBiomas não é verdade-terreno. Para avaliar acurácia do Aurora, é necessária classificação independente, amostragem probabilística, separação espacial, rótulos independentes e intervalos de confiança compatíveis com o desenho amostral.

Status inicial: código e testes sintéticos validam o cálculo. Nenhum resultado ambiental numérico será declarado antes de processar GeoTIFFs reais e registrar sua proveniência.
