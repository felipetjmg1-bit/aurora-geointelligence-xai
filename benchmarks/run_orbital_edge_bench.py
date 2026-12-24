"""Repeatable deterministic benchmark for the Orbital X-37 CPU path."""

from __future__ import annotations

import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aurora_geointelligence.orbital_edge_pipeline import run_pipeline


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


def main(repetitions=5):
    rows = []
    for index in range(repetitions):
        out = ROOT / "outputs" / f"orbital_benchmark_{index + 1}"
        started = time.perf_counter()
        result = run_pipeline(output_dir=out, seed=37)
        wall_ms = (time.perf_counter() - started) * 1000
        package = out / "alert_package.json"
        rows.append({
            "run": index + 1,
            "wall_ms": round(wall_ms, 3),
            "package_bytes": package.stat().st_size,
            "cloud_discard": result["quality"]["discard_scene"],
            "stage_timings_ms": result["runtime"]["stage_timings_ms"],
        })
    summary = {
        "benchmark": "Aurora Orbital X-37",
        "input": "synthetic deterministic fixture; not satellite observations",
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor() or "not exposed by platform.processor()",
            "logical_cores": os.cpu_count(),
            "process_peak_rss_mb": _peak_rss_mb(),
        },
        "repetitions": repetitions,
        "runs": rows,
        "wall_ms": _summary([row["wall_ms"] for row in rows]),
        "package_bytes": _summary([row["package_bytes"] for row in rows]),
        "cloud_discard_rate": round(
            sum(row["cloud_discard"] for row in rows) / len(rows), 6
        ),
        "memory_note": (
            "Process peak RSS is a process high-water mark and includes interpreter/import baseline. "
            "It is not a per-stage measurement. This synthetic benchmark does not establish edge readiness."
        ),
    }
    path = ROOT / "benchmarks" / "orbital_edge_results.json"
    path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
