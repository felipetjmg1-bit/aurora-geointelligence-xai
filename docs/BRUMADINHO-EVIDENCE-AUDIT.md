# Auditoria automática das evidências de Brumadinho

O script `scripts/audit_brumadinho_evidence.py` audita offline o pacote de processamento. Verifica SHA-256, metadados GeoTIFF, CRS, pixels válidos, alinhamento das grades NDVI por tile, alinhamento MapBiomas e proximidade sazonal das datas Sentinel-2. O JSON e CSV são publicados no artefato do GitHub Actions.

## Execução local

```bash
python scripts/audit_brumadinho_evidence.py artifacts/brumadinho-pilot --output artifacts/brumadinho-pilot/evidence_audit.json
```

Requer NumPy e Rasterio, sem GPU.

## Interpretação

- `PASS`: a verificação técnica específica passou.
- `REVIEW`: exige análise adicional, não significa automaticamente raster incorreto.
- `PASS_WITH_SCIENTIFIC_REVIEW`: não é certificação científica nem aprovação para decisão pública.
- Cobertura SCL alta é triagem quantitativa; não equivale a inspeção visual da máscara.
- Proximidade do dia-do-ano não controla diferenças de precipitação, fenologia, manejo ou atmosfera.
- MapBiomas é comparador temático, não verdade de campo para validar a própria classificação.

## Auditoria manual do artefato Run #10 (06/12/2026)

Foram inspecionados nove GeoTIFFs, todos com CRS e pixels válidos. As grades NDVI 2024/2025/delta coincidem por tile; os rasters MapBiomas 2024/2025 também compartilham grade. As frações SCL válidas foram 98,10%, 97,97%, 94,00% e 94,30%.

As datas pareadas foram 19/07/2024–29/06/2025 (345 dias decorridos; diferença de 21 dias no dia-do-ano) em T23KNT e 23/08/2024–10/08/2025 (352 dias decorridos; diferença de 14 dias no dia-do-ano) em T23KPT. A proximidade sazonal é razoável, mas não elimina variação meteorológica, fenológica ou de manejo. Os deltas NDVI permanecem descritivos.

O artefato não contém máscara binária de evento do Aurora congelada nem rótulos independentes interpretados por especialistas. Portanto, não há base para anunciar acurácia, F1, precisão ou recall do Aurora neste piloto. Não use transições MapBiomas como referência para validar o próprio MapBiomas.
