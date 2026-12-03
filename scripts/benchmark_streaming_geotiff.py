"""Reproducible CPU/RAM benchmark for the streaming GeoTIFF pipeline.

Run: python scripts/benchmark_streaming_geotiff.py\nDefault scenarios: 512, 1024, 2048 and 4096 pixels per side.
Each raster size runs in a separate child process so ru_maxrss is per scenario.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
try:
    import resource
except ImportError:  # Windows
    resource = None
import subprocess
import sys
import tempfile
import time

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _make_scene(path: Path, size: int) -> None:
    profile = {
        "driver": "GTiff", "height": size, "width": size, "count": 3,
        "dtype": "uint16", "crs": "EPSG:4326",
        "transform": from_origin(-50, 10, 0.0001, 0.0001),
        "nodata": 0, "compress": "deflate", "tiled": True,
        "blockxsize": 256, "blockysize": 256,
    }
    with rasterio.open(path, "w", **profile) as ds:
        for row in range(0, size, 256):
            for col in range(0, size, 256):
                h, w = min(256, size-row), min(256, size-col)
                rr, cc = np.indices((h, w), dtype=np.uint16)
                bands = np.stack([
                    ((rr + row) % 4095 + 1),
                    ((cc + col) % 4095 + 1),
                    (((rr + row) * 2 + (cc + col)) % 4095 + 1),
                ]).astype(np.uint16)
                from rasterio.windows import Window
                ds.write(bands, window=Window(col, row, w, h))


def _peak_rss_mb() -> float | None:
    if resource is None:
        return None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux reports KiB; macOS reports bytes.
    return round(value / (1024 if platform.system() != "Darwin" else 1024 * 1024), 2)


def _worker(size: int, workdir: Path) -> dict:
    from aurora_geointelligence.streaming_analysis import run_geotiff_analysis
    source = workdir / f"synthetic-{size}.tif"
    _make_scene(source, size)
    started = time.perf_counter()
    _, _, _, archive_path, report_json = run_geotiff_analysis(
        str(source), n_clusters=5, block_size=512, sample_limit=100_000,
    )
    elapsed = time.perf_counter() - started
    report = json.loads(report_json)
    result = {
        "width": size, "height": size,
        "pixels": size * size,
        "valid_pixels": report["execution"]["valid_pixels"],
        "elapsed_seconds": round(elapsed, 3),
        "peak_rss_mb": _peak_rss_mb(),
        "input_bytes": source.stat().st_size,
        "output_archive_bytes": Path(archive_path).stat().st_size,
        "input_sha256": report["input"]["sha256"],
        "block_size": report["preprocessing"]["block_size"],
        "sample_limit": report["preprocessing"]["sample_limit"],
        "algorithm": report["analysis"]["algorithm"],
    }
    Path(archive_path).unlink(missing_ok=True)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--sizes", type=int, nargs="+", default=[512, 1024, 2048, 4096])
    parser.add_argument("--output", type=Path, default=Path("benchmark-results/streaming-geotiff.json"))
    args = parser.parse_args()

    if any(size < 32 for size in args.sizes) or args.size < 32:
        raise SystemExit("Os tamanhos devem ser de pelo menos 32 pixels.")
    if args.worker:
        if args.workdir is None:
            raise SystemExit("--workdir é obrigatório no modo worker")
        print(json.dumps(_worker(args.size, args.workdir), ensure_ascii=False))
        return

    results = []
    with tempfile.TemporaryDirectory(prefix="aurora-benchmark-") as temp:
        for size in args.sizes:
            completed = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker",
                 "--size", str(size), "--workdir", temp],
                check=True, capture_output=True, text=True,
            )
            results.append(json.loads(completed.stdout.strip().splitlines()[-1]))

    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "benchmark": "Aurora GeoIntelligence XAI streaming GeoTIFF",
        "created_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "environment": {"python": sys.version.split()[0], "platform": platform.platform()},
        "scenarios": results,
        "note": "Peak RSS is process high-water mark per isolated scenario; results depend on hardware, GDAL, and dependency versions.",
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"Relatório salvo em: {output}")


if __name__ == "__main__":
    main()
