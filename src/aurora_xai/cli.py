"""Command-line entry point for deterministic CPU-first Aurora XAI analysis."""

import argparse
import json
import os
from pathlib import Path

import numpy as np

from .clustering import cluster_spectra
from .config import AnalysisConfig
from .indices import calculate_indices
from .raster import read_scene
from .report import build_report


def _ensure_output_is_distinct(input_path: str | Path, output_path: str | Path) -> Path:
    """Reject output paths that refer to the source raster, including filesystem aliases."""
    source = Path(input_path).expanduser().resolve(strict=True)
    destination = Path(output_path).expanduser().resolve(strict=False)

    aliases = source == destination
    if not aliases and destination.exists():
        try:
            aliases = os.path.samefile(source, destination)
        except OSError:
            aliases = False

    if aliases:
        raise ValueError(
            f"Output path ({destination}) aliases the input raster ({source}); "
            "choose a different output path to preserve the source data."
        )
    if destination.exists() and destination.is_dir():
        raise ValueError(f"Output path is a directory, not a report file: {destination}")
    return destination


def analyze(input_path, output_path, band_map, clusters=5):
    destination = _ensure_output_is_distinct(input_path, output_path)
    config = AnalysisConfig(band_map=band_map, clusters=clusters).validate()
    bands, metadata = read_scene(input_path, config.band_map, config.max_pixels)
    indices = calculate_indices(bands)
    matrix = np.column_stack([bands[key].reshape(-1) for key in config.band_map])
    labels, info = cluster_spectra(matrix, config.clusters, config.random_state)
    report = build_report(input_path, config, metadata, bands, indices, labels, info)

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="aurora-xai")
    subparsers = parser.add_subparsers(dest="command", required=True)
    command = subparsers.add_parser("analyze")
    command.add_argument("--input", required=True)
    command.add_argument("--output", required=True)
    command.add_argument(
        "--bands", default="red:1,green:2,nir:3,swir1:4,swir2:5"
    )
    command.add_argument("--clusters", type=int, default=5)

    args = parser.parse_args(argv)
    try:
        band_map = {
            key: int(value)
            for key, value in (
                part.split(":", maxsplit=1) for part in args.bands.split(",")
            )
        }
        report = analyze(args.input, args.output, band_map, args.clusters)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(
        json.dumps(
            {
                "output": str(Path(args.output)),
                "report_sha256": report["provenance"]["report_content_sha256"],
            }
        )
    )
    return 0
