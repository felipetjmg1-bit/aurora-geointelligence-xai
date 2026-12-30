# Evidência de aquisição pública — execução 30/12/2026

## Execução reproduzível

- GitHub Actions: [Aurora TRL6 evidence validation, run #49](https://github.com/felipetjmg1-bit/aurora-geointelligence-xai/actions/runs/52762756609)
- Job de aquisição pública: concluído com sucesso.
- Artefato: `aurora-real-sentinel2-mapbiomas-evidence` (report.json, report.md e GeoTIFF).
- Artifact ID: `18246121080`.
- SHA-256 do ZIP do artefato: `cc22fd9e68f2970368f7f993f0c1478b78fc1d2e4b0902e1dd776cf108f80d26`.

## Cena adquirida

- Catálogo: Element84 Earth Search STAC, coleção `sentinel-2-l2a`.
- Item: `S2C_23KNT_20250629_0_L2A`.
- Plataforma: Sentinel-2C.
- Aquisição: 29/06/2025 13:18:13 UTC.
- Cobertura de nuvens declarada no catálogo: 0,001377% (metadado da cena inteira; não é medição da AOI).
- AOI: recorte aproximado em Brumadinho/MG, bounds WGS84 `[-44.20, -20.15, -44.18, -20.13]`; confirmar a geometria antes de atribuir a área a um imóvel, empreendimento ou limite municipal.
- Raster: 210 × 222 pixels, 10 m, EPSG:32723, 46.620 pixels válidos.
- Bandas: B04 red, B03 green, B08 NIR, B11 SWIR1 e B12 SWIR2.
- SCL: máscara aplicada; 0 pixels mascarados dentro deste recorte, o que não significa ausência de nuvens na cena inteira.
- SHA-256 do GeoTIFF de entrada: `1c5adb5aa8c24f1addfa96c9fc3cf376fb90915abcb0d5b8cf54f2d700970417`.
- SHA-256 do conteúdo normalizado do relatório: `18f470d26a73c51760cc76179089a8fb824d512f677d2d3dfcd10eac2fc25f4e`.

## Resultados que o relatório permite afirmar

- O processamento de Sentinel-2 real foi executado, com bandas mapeadas e escalas/offsets aplicados.
- Foram calculados índices NDVI, NDWI e NBR e agrupamento não supervisionado MiniBatchKMeans para triagem exploratória.
- Os IDs dos clusters são grupos espectrais sem rótulo e não representam classes temáticas validadas.
- O relatório não comprova desmatamento, mineração, recuperação, degradação ou causalidade.

## Bloqueio de referência e licença

- A tentativa de baixar a referência MapBiomas nesta execução retornou HTTP 403 (`RasterioIOError`).
- **Nenhuma métrica de comparação com MapBiomas foi calculada nesta execução.** O job foi desenhado para registrar a referência como indisponível, sem inventar métricas.
- O item STAC não declara licença individual (`item_license: null`) e a coleção reporta `license: proprietary`. Embora o aviso legal oficial do Copernicus permita uso gratuito, integral e aberto dos dados Sentinel, inclusive reprodução, distribuição, adaptação e combinação, a licença da cópia/serviço e a inconsistência do metadado precisam ser reconciliadas antes de reutilizar este item específico em entrega comercial.
- Para trabalho pago, registrar a fonte e a licença efetivamente aplicável ao arquivo utilizado; preferir acesso oficial Copernicus quando a licença do intermediário não estiver clara.

## Próximos passos para fortalecer a evidência

1. Resolver a origem do HTTP 403 da referência MapBiomas e arquivar a versão/licença exata.
2. Obter segunda data compatível, mesma área, grade e condições sazonais, com fonte/licença verificadas.
3. Comparar com referência independente adequada e/ou dados de campo autorizados.
4. Fazer revisão visual especializada de nuvens, sombras, bordas, água, solo e co-registro.
5. Só então discutir métricas de concordância/validação, sem chamar referência cartográfica de verdade de campo.

**Conclusão:** há evidência auditável de aquisição e processamento de uma cena Sentinel-2 real. Esta execução, isoladamente, não constitui validação de mudança temporal, classificação ambiental ou comprovação de TRL 6.
