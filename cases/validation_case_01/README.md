# Caso de validação territorial 01

Área de interesse nominal: Parque Distrital Boca da Mata, DF. O nome da área não prova que um raster a cobre.

Processamento de cena multibanda real:

```bash
PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --input /caminho/cena_multibanda.tif
```

Teste offline determinístico (não é dado satelital):

```bash
PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --allow-synthetic
```

Para comprovação TRL 6, registrar item STAC, coleção, data, licença, bandas, escala, CRS, interseção espacial da área e referência independente. A fixture sintética nunca deve ser apresentada como evidência ambiental.
