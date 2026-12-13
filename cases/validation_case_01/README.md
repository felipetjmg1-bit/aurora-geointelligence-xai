# Caso de validação territorial 01

A opção `--fetch-stac` consulta a API pública Earth Search para Sentinel-2 L2A (coleção `sentinel-2-l2a`) em uma AOI aproximada de Brumadinho, MG, e lê os COGs B04/B03/B08/B11/B12 por janelas HTTP. Não requer chave paga. A aquisição é uma etapa de descoberta e processamento, não uma validação científica.

```bash
PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac
```

Fallback offline determinístico, apenas para teste de software:

```bash
PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac --allow-synthetic-fallback
```

Também é possível fornecer um GeoTIFF local com `--input`. O modo sintético sempre recebe a marca `SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE` e nunca deve ser citado como observação ambiental.

Antes de uso científico, conferir item STAC, data, licença, cobertura de nuvens, reflectância/escala, CRS, transform, bounds e alinhamento das bandas. Para TRL 6, acrescentar referência independente, protocolo de amostragem, métricas com incerteza e validação no ambiente relevante.
