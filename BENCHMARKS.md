# Benchmarks CPU-first

## Escopo e interpretação

Os benchmarks distinguem três coisas:

1. **Algoritmo sintético:** arrays determinísticos para medir índices espectrais e MiniBatchKMeans. Não são observações Sentinel-2.
2. **I/O GeoTIFF real:** leitura por janelas de um arquivo Sentinel-2 adquirido no job de evidência pública. O relatório registra hash, metadados, número de pixels e bytes lidos. Cache do sistema operacional não é controlado.
3. **Orbital X-37:** repetição do pipeline heurístico em fixture sintética, com medição de latência e pico de RSS do processo. Não demonstra qualificação orbital.

## Métricas

- Latência: cinco execuções por workload, mediana, mínimo, máximo e desvio padrão.
- Memória Python: `tracemalloc`, que não representa todas as alocações nativas.
- RSS: `resource.getrusage(RUSAGE_SELF).ru_maxrss`, high-water mark do processo, incluindo runtime/imports. Não é uma medida isolada por etapa.
- Ambiente: Python, sistema operacional, processador quando exposto pelo host e núcleos lógicos.
- Docker: tamanho final, ID da imagem, arquitetura e sistema operacional registrados como artefato CI.

## Reprodução

Algoritmo sintético:

```bash
PYTHONPATH=src python benchmarks/run_cpu_bench.py --repetitions 5
```

I/O de GeoTIFF real:

```bash
PYTHONPATH=src python benchmarks/run_cpu_bench.py \
  --skip-synthetic \
  --repetitions 5 \
  --geotiff-input /path/to/sentinel2_public_aoi.tif \
  --output /tmp/real_geotiff_benchmark.json
```

Orbital X-37:

```bash
PYTHONPATH=src python benchmarks/run_orbital_edge_bench.py
```

## Limites

Resultados dependem do host, do armazenamento, do estado de cache e das versões de bibliotecas. Não extrapolar resultados do runner CI para um equipamento edge diferente. Não declarar limite de 1 GB, prontidão edge, qualificação orbital ou desempenho operacional sem medições no hardware-alvo. Nenhum resultado deve ser estimado ou preenchido manualmente.
