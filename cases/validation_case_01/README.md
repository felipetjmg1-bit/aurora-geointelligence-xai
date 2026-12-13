# Caso de validação territorial 01

## Aquisição e análise

O caso consulta Earth Search STAC para Sentinel-2 L2A na AOI aproximada de Brumadinho/MG, lê COGs públicos por janelas HTTP, aplica escala/offset dos metadados raster:bands quando fornecidos e exige SCL para mascarar nuvens, cirrus, sombras, pixels defeituosos e no-data.

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac

## Comparação com referência cartográfica

A opção --fetch-mapbiomas-reference lê por janela o GeoTIFF público MapBiomas Brasil, Coleção 11, ano 2025, resolução nominal de 30 m. O agrupamento e a calibração dos códigos de referência são ajustados na metade oeste; a metade leste é mantida para avaliação espacial.

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --fetch-stac --fetch-mapbiomas-reference

As métricas são concordância com produto cartográfico externo, não verdade de campo. A Coleção 11 e o GeoTIFF anual estão descritos em:
https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/

## Fallback offline

    PYTHONPATH=src python cases/validation_case_01/run_validation_case.py --allow-synthetic-fallback

A fixture recebe a marca SYNTHETIC_TEST_FIXTURE_NOT_SATELLITE. A comparação com MapBiomas é bloqueada quando o input é sintético.

Para GeoTIFF local, use --input /caminho/cena.tif e, se disponível, --mapbiomas-reference /caminho/referencia.tif. Verifique data, CRS, bounds, resolução, legenda e compatibilidade temporal antes de interpretar as métricas.


Se o endpoint público do GeoTIFF responder 403, o relatório mantém a aquisição Sentinel-2 e registra reference_status=UNAVAILABLE, sem calcular métricas fictícias. Use um GeoTIFF de referência obtido legitimamente com --mapbiomas-reference /caminho/referencia.tif. Para exigir a comparação, acrescente --strict-reference. O relatório inclui SHA-256 da janela de pixels da referência quando a leitura é bem-sucedida.
