# Protocolo de benchmark CPU e memória

## Objetivo

Medir tempo de execução, pico de memória residente (RSS), bytes de entrada/saída e contagem de pixels para o pipeline GeoTIFF por janelas. Não publicar números sem executar o benchmark no hardware descrito.

## Execução

Com Python 3.11 e dependências instaladas:

```bash
python scripts/benchmark_streaming_geotiff.py --sizes 512 1024 2048 --output benchmark-results/streaming-geotiff.json
```

Para cenários maiores, execute separadamente e confirme espaço temporário disponível:

```bash
python scripts/benchmark_streaming_geotiff.py --sizes 4096 --output benchmark-results/streaming-geotiff-4096.json
```

Cada cenário roda em subprocesso separado. Em sistemas sem o módulo `resource`, o campo de pico RSS pode ser nulo. O relatório contém versão do Python, plataforma, tempo, RSS quando disponível, tamanhos, hash, janela e amostragem.

## Registro obrigatório ao publicar resultados

- Modelo de CPU, número de núcleos e RAM instalada.
- Sistema operacional e arquitetura.
- Python, NumPy, Rasterio, GDAL e scikit-learn.
- Tamanho e número de bandas do raster.
- CRS, compressão, tipo de dado, NoData e tamanho de janela.
- Comando completo e arquivo JSON gerado.
- Repetições realizadas e política para aquecimento/cache.

## Interpretação

- Compare cenários no mesmo hardware e ambiente.
- Não extrapole linearmente de 2048² para cenas maiores.
- RSS inclui runtime, bibliotecas nativas e buffers, não apenas arrays Python.
- O gerador cria dados sintéticos; o benchmark não mede desempenho em todos os sensores, formatos ou rasters reais.
- Um benchmark aprovado não representa validação científica nem acurácia temática.

## Critérios de aceite sugeridos

- Todos os cenários terminam sem erro.
- O número de pixels válidos corresponde ao esperado.
- O hash de entrada aparece no relatório.
- Os arquivos de saída abrem com Rasterio e preservam CRS, transform e dimensões.
- O pico de RSS é registrado quando a plataforma permite.
- Resultados e ambiente são anexados à release, sem prometer limites universais.
