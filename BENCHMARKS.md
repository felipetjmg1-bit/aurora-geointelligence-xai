# Benchmarks CPU-first

**Execução medida em CI:** 13/12/2026 14:52:18 UTC. Python 3.11; quatro núcleos lógicos no runner Azure. O identificador do modelo físico da CPU não foi exposto por platform.processor().

Os dados são arrays sintéticos determinísticos, não cenas Sentinel-2. Resolução geométrica assumida: 10 m/pixel. Throughput é uma estimativa derivada dessa resolução, não vazão observada de uma cena real.

| Tile | Latência (ms) | Pico tracemalloc (MB) | Throughput (km²/min) |
|---:|---:|---:|---:|
| 256×256 | 111.480 | 5.401 | 3527.242823 |
| 512×512 | 1012.841 | 20.803 | 1552.923220 |
| 1024×1024 | 15235.094 | 83.049 | 412.958134 |

**Limites:** tracemalloc contabiliza alocações Python rastreadas e pode não incluir todas as alocações nativas de NumPy/scikit-learn. Estes resultados não comprovam o limite total de RSS inferior a 1 GB nem desempenho em hardware de 2 vCPUs. Execute no equipamento-alvo antes de publicar uma alegação de capacidade.

Reprodução: PYTHONPATH=src python benchmarks/run_cpu_bench.py. Resultados brutos em benchmarks/results.json.
