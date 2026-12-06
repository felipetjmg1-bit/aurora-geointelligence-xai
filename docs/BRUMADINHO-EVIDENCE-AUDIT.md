# Auditoria automática das evidências de Brumadinho

O script `scripts/audit_brumadinho_evidence.py` audita offline o pacote produzido por `scripts/process_brumadinho_pilot.py`. Ele verifica integridade SHA-256, metadados GeoTIFF, CRS, pixels válidos, alinhamento das grades NDVI por tile, alinhamento dos rasters MapBiomas e intervalos entre datas Sentinel-2. O relatório JSON e o CSV de verificações são publicados junto ao artefato do GitHub Actions.

## Execução local

```bash
python scripts/audit_brumadinho_evidence.py artifacts/brumadinho-pilot --output artifacts/brumadinho-pilot/evidence_audit.json
```

O comando requer apenas NumPy e Rasterio, sem GPU.

## Interpretação

- `PASS` significa que a verificação técnica específica passou.
- `REVIEW` indica análise adicional; não significa automaticamente que o raster está incorreto.
- `PASS_WITH_SCIENTIFIC_REVIEW` não é certificação científica nem aprovação para decisão pública.
- Cobertura SCL alta é apenas triagem quantitativa; inspeção visual da máscara e adequação temporal continuam necessárias.
- Diferenças entre datas anuais não são removidas por alinhamento de grade. Fenologia, precipitação, manejo e condições atmosféricas podem explicar parte da variação de NDVI.
- A comparação MapBiomas não constitui verdade de campo e não pode validar a própria classificação MapBiomas.

## Auditoria manual do artefato Run #10 (06/12/2026)

A inspeção do ZIP encontrou nove GeoTIFFs, todos com CRS e pixels válidos. As grades de NDVI 2024/2025/delta coincidem em cada tile; os dois rasters MapBiomas anuais também compartilham a mesma grade. As frações válidas SCL informadas para as quatro cenas foram 98,10%, 97,97%, 94,00% e 94,30%.

As datas pareadas foram 19/07/2024–29/06/2025 (345 dias) no tile T23KNT e 23/08/2024–10/08/2025 (352 dias) no T23KPT. Esses intervalos não são comparações de aniversário e não controlam diferenças fenológicas ou meteorológicas. Portanto, as diferenças de NDVI devem permanecer descritivas.

O artefato não contém uma máscara binária de evento produzida pelo Aurora congelada para teste, nem rótulos independentes interpretados por especialistas. Assim, não há base para calcular ou anunciar acurácia, F1, precisão ou recall do Aurora neste piloto. Não use as transições MapBiomas como amostras de referência para validar o próprio MapBiomas.
