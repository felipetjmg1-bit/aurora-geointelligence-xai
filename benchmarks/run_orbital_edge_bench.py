"""Small deterministic benchmark for the Orbital X-37 CPU path."""
import json
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from aurora_geointelligence.orbital_edge_pipeline import run_pipeline


def main():
    rows = []
    for index in range(3):
        out = ROOT / "outputs" / f"orbital_benchmark_{index + 1}"
        tracemalloc.start()
        started = time.perf_counter()
        result = run_pipeline(output_dir=out, seed=37)
        wall_ms = (time.perf_counter() - started) * 1000
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        package = out / "alert_package.json"
        rows.append({"run": index + 1, "wall_ms": round(wall_ms, 3),
                     "python_peak_alloc_mb": round(peak / 1048576, 3),
                     "package_kb": round(package.stat().st_size / 1024, 3),
                     "cloud_discard": result["quality"]["discard_scene"],
                     "stages_ms": result["runtime"]["stage_timings_ms"]})
    summary = {"benchmark": "Aurora Orbital X-37", "input": "synthetic deterministic fixture",
               "python": platform.python_version(), "platform": platform.platform(),
               "runs": rows, "mean_wall_ms": round(statistics.mean(x["wall_ms"] for x in rows), 3),
               "mean_python_peak_alloc_mb": round(statistics.mean(x["python_peak_alloc_mb"] for x in rows), 3),
               "mean_package_kb": round(statistics.mean(x["package_kb"] for x in rows), 3),
               "cloud_discard_rate": round(sum(x["cloud_discard"] for x in rows) / len(rows), 6),
               "memory_note": "tracemalloc is not total process RSS."}
    path = ROOT / "benchmarks" / "orbital_edge_results.json"
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
