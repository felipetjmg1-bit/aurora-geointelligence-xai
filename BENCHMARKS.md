# Benchmarks CPU-first

<badge>Execução medida em CI, 13/12/2026 14:25:40 UTC</badge>

Ambiente: `Linux-7.0.0-1020-azure-x86_64-with-glibc2.43`, 4 núcleos lógicos, Python 3.11.18. CPU model não foi exposto pelo runner (`platform.processor()` retornou vazio). Dados são matrizes sintéticas determinísticas, não observações Sentinel-2. Resolução espacial assumida: 10 m/pixel. O throughput é uma estimativa geométrica derivada dessa resolução.

| Tile | Latência (ms) | Pico tracemalloc (MB) | Throughput (km²/min) |
|---:|---:|---:|---:|
| 256×256 | 104.625 | 5.402 | 3758.353478 |
| 512×512 | 1026.756 | 20.802 | 1531.876864 |
| 1024×1024 | 16410.887 | 83.05 | 383.370863 |

**Interpretação:** o tempo cresce acentuadamente no tile 1024². O benchmark não demonstra desempenho de cenas reais, nem comportamento em hardware de 2 vCPUs. Tracemalloc contabiliza alocações rastreadas em Python e pode não capturar toda a memória nativa de NumPy/scikit-learn. Para reproduzir no seu host: `PYTHONPATH=src python benchmarks/run_cpu_bench.py`. Os resultados brutos estão em [benchmarks/results.json](benchmarks/results.json).
