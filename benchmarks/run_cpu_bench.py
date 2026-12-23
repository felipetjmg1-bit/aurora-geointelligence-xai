#!/usr/bin/env python3
"""Repeatable CPU benchmark with process RSS and optional real GeoTIFF I/O."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aurora_xai.clustering import cluster_spectra
from aurora_xai.indices import calculate_indices


def _peak_rss_mb():
    try:
        import resource
    except ImportError:
        return None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if platform.system() == "Darwin":
        return round(value / (1024 * 1024), 3)
    return round(value / 1024, 3)


def _summary(values):
    return {
        "median": round(statistics.median(values), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
        "stdev": round(statistics.stdev(values), 3) if len(values) > 1 else 0.0,
    }


def benchmark_synthetic(repetitions=5):
    rows = []
    for size in (256, 512, 1024):
        latencies = []
        python_peaks = []
        for repetition in range(repetitions):
            rng = np.random.default_rng(20261213 + size)
            bands = {
                key: rng.random((size, size), dtype=np.float32)
                for key in ("red", "green", "nir", "swir1", "swir2")
            }
            tracemalloc.start()
            started = time.perf_counter()
            indices = calculate_indices(bands)
            matrix = np.column_stack([bands[key].ravel() for key in bands])
            labels, _ = cluster_spectra(matrix, 5, 42)
            elapsed = (time.perf_counter() - started) * 1000
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            latencies.append(elapsed)
            python_peaks.append(peak / 1048576)
            if labels.size != size * size:
                raise RuntimeError("Benchmark returned an unexpected label count.")
            if not np.isfinite(indices["NDVI"]).all():
                raise RuntimeError("Synthetic benchmark unexpectedly produced invalid NDVI.")
        rows.append({
            "tile_pixels": size,
            "repetitions": repetitions,
            "latency_ms": _summary(latencies),
            "python_tracemalloc_peak_mb": _summary(python_peaks),
            "pixels": size * size,
            "data_kind": "synthetic deterministic arrays; not satellite observations",
        })
    return rows


def benchmark_geotiff(path, repetitions=5):
    import rasterio

    source = Path(path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise FileNotFoundError(source)
    durations = []
    pixel_counts = []
    bytes_read = []
    metadata = None
    for _ in range(repetitions):
        started = time.perf_counter()
        pixels = 0
        read_bytes = 0
        with rasterio.open(source, driver="GTiff") as dataset:
            if dataset.driver != "GTiff":
                raise ValueError(f"Expected GTiff, got {dataset.driver}")
            metadata = {
                "width": dataset.width,
                "height": dataset.height,
                "band_count": dataset.count,
                "dtype": list(dataset.dtypes),
                "crs": dataset.crs.to_string() if dataset.crs else None,
                "resolution": list(dataset.res),
                "file_size_bytes": source.stat().st_size,
            }
            for _, window in dataset.block_windows(1):
                block = dataset.read(window=window, masked=True)
                pixels += int(window.width * window.height)
                read_bytes += int(block.nbytes)
        durations.append((time.perf_counter() - started) * 1000)
        pixel_counts.append(pixels)
        bytes_read.append(read_bytes)
    return {
        "source_path": str(source),
        "source_sha256": __import__("hashlib").sha256(source.read_bytes()).hexdigest(),
        "source_metadata": metadata,
        "repetitions": repetitions,
        "read_latency_ms": _summary(durations),
        "pixels_read_per_run": pixel_counts,
        "array_bytes_read_per_run": bytes_read,
        "measurement": "actual GeoTIFF block-window reads; cache state is not controlled",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geotiff-input")
    parser.add_argument("--skip-synthetic", action="store_true")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--output", default=str(ROOT / "benchmarks" / "results.json"))
    args = parser.parse_args()
    if args.repetitions < 2:
        parser.error("--repetitions must be at least 2.")

    result = {
        "benchmark": "Aurora CPU-first spectral indices and MiniBatchKMeans",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor() or "not exposed by platform.processor()",
            "logical_cores": os.cpu_count(),
            "process_peak_rss_mb": _peak_rss_mb(),
        },
        "repetitions_per_workload": args.repetitions,
        "synthetic_array_results": [] if args.skip_synthetic else benchmark_synthetic(args.repetitions),
        "real_geotiff_io": (
            benchmark_geotiff(args.geotiff_input, args.repetitions)
            if args.geotiff_input else None
        ),
        "interpretation": (
            "Synthetic algorithm timings and real GeoTIFF file I/O are separate. "
            "tracemalloc is Python-tracked allocation, not total process RSS. "
            "Process peak RSS is a process high-water mark and includes interpreter/import baseline. "
            "GeoTIFF cache state is not controlled; these measurements are host-specific."
        ),
    }
    output = Path(args.output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
