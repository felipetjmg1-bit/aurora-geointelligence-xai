# Benchmarks CPU-first

Execute `PYTHONPATH=src python benchmarks/run_cpu_bench.py`. O script mede o host atual, salva `benchmarks/results.json` e atualiza esta tabela. Matrizes sintéticas determinísticas não representam cenas de satélite. Tracemalloc pode não capturar toda a memória nativa de NumPy/scikit-learn.
