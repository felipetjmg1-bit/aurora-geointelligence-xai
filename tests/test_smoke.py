"""Fast smoke tests for the CPU-first Aurora application and analysis pipeline."""

from __future__ import annotations

import importlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_main_application_imports_without_starting_server():
    """Import the Gradio application without launching its web server."""
    app = importlib.import_module("app")

    assert app is not None
    assert hasattr(app, "demo")


def test_cpu_pipeline_generates_traceable_report(tmp_path):
    """Run the real analysis path on a tiny synthetic RGB image."""
    from aurora_geointelligence import core

    pixels = np.zeros((48, 64, 3), dtype=np.uint8)
    pixels[:24, :32] = [20, 100, 180]
    pixels[:24, 32:] = [40, 190, 70]
    pixels[24:, :32] = [220, 150, 40]
    pixels[24:, 32:] = [160, 50, 100]

    source = tmp_path / "aurora-smoke.png"
    Image.fromarray(pixels).save(source)

    original, overlay, index_image, archive_path, report_json = (
        core.run_analysis(str(source), n_clusters=4)
    )

    try:
        report = json.loads(report_json)
        assert original.size == overlay.size
        assert index_image is None
        assert report["validation"]["scientific_accuracy_claimed"] is False
        assert report["analysis"]["effective_clusters"] == 4

        with zipfile.ZipFile(archive_path) as archive:
            names = set(archive.namelist())
            assert {
                "analysis_report.json",
                "cluster_mask.png",
                "overlay.png",
            }.issubset(names)

            bundled_report = json.loads(
                archive.read("analysis_report.json")
            )
            assert bundled_report["analysis"]["effective_clusters"] == 4
    finally:
        Path(archive_path).unlink(missing_ok=True)
