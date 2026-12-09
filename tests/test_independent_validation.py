import csv
import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from scripts.independent_validation import prepare_sample, evaluate_sample


def write_prediction(path, values):
    with rasterio.open(
        path, "w", driver="GTiff", height=values.shape[0], width=values.shape[1],
        count=1, dtype="uint8", crs="EPSG:32723",
        transform=from_origin(600000, 7800000, 10, 10), nodata=255,
    ) as dst:
        dst.write(values.astype("uint8"), 1)
    return path


def test_prepare_sample_is_reproducible_weighted_and_unlabeled(tmp_path):
    values = np.zeros((256, 256), dtype=np.uint8)
    block = 32
    for row in range(0, 256, block):
        for col in range(0, 256, block):
            values[row:row + block, col:col + block] = (
                1 if ((row // block + col // block) % 2) else 0
            )
    raster = write_prediction(tmp_path / "prediction.tif", values)
    first = tmp_path / "sample-a.csv"
    second = tmp_path / "sample-b.csv"
    design = prepare_sample(
        raster, first, block_size=block, max_blocks_per_class=30, random_state=19
    )
    prepare_sample(
        raster, second, block_size=block, max_blocks_per_class=30, random_state=19
    )

    assert first.read_bytes() == second.read_bytes()
    assert design["sample_count"] == 60
    assert design["strata"]["0"]["sampled_blocks"] == 30
    assert design["strata"]["1"]["sampled_blocks"] == 30
    assert abs(
        design["strata"]["0"]["estimated_population_from_weights"]
        - design["strata"]["0"]["population_pixels"]
    ) < 1e-6
    with first.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert all(row["reference_label"] == "" for row in rows)
    assert all(float(row["design_weight"]) > 0 for row in rows)
    sidecar = json.loads(first.with_suffix(".csv.design.json").read_text())
    assert sidecar["prediction_raster"]["sha256"]


def test_evaluate_sample_reports_weighted_metrics_and_intervals(tmp_path):
    values = np.zeros((256, 256), dtype=np.uint8)
    block = 32
    for row in range(0, 256, block):
        for col in range(0, 256, block):
            values[row:row + block, col:col + block] = (
                1 if ((row // block + col // block) % 2) else 0
            )
    raster = write_prediction(tmp_path / "prediction.tif", values)
    sample = tmp_path / "sample.csv"
    prepare_sample(raster, sample, block_size=block, max_blocks_per_class=30, random_state=21)

    with sample.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = reader.fieldnames
    for row in rows:
        row["reference_label"] = row["prediction"]
        row["reference_confidence"] = "high"
        row["reference_source"] = "Independent orthophoto, licensed"
        row["reference_date_before"] = "2024-08-15"
        row["reference_date_after"] = "2025-08-15"
        row["interpreter"] = "reviewer-01"
    with sample.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    report_path = tmp_path / "report.json"
    report = evaluate_sample(sample, report_path, bootstrap_repeats=100, random_state=3)
    assert report["metrics"]["precision_user_accuracy_change"] == pytest.approx(1.0)
    assert report["metrics"]["recall_producer_accuracy_change"] == pytest.approx(1.0)
    assert report["metrics"]["f1_change"] == pytest.approx(1.0)
    assert report["metrics"]["iou_change"] == pytest.approx(1.0)
    assert report["confidence_intervals_95_stratified_block_bootstrap"]["f1_change"]["lower_95"] == pytest.approx(1.0)
    assert report_path.exists()


def test_evaluate_sample_rejects_missing_reference_provenance(tmp_path):
    values = np.zeros((256, 256), dtype=np.uint8)
    block = 32
    for row in range(0, 256, block):
        for col in range(0, 256, block):
            values[row:row + block, col:col + block] = (
                1 if ((row // block + col // block) % 2) else 0
            )
    raster = write_prediction(tmp_path / "prediction.tif", values)
    sample = tmp_path / "sample.csv"
    prepare_sample(raster, sample, block_size=block, max_blocks_per_class=30, random_state=23)
    with sample.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = reader.fieldnames
    for row in rows:
        row["reference_label"] = row["prediction"]
        row["reference_confidence"] = "high"
        row["reference_source"] = ""
        row["reference_date_before"] = "2024-08-15"
        row["reference_date_after"] = "2025-08-15"
        row["interpreter"] = "reviewer-01"
    with sample.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Proveniência incompleta"):
        evaluate_sample(sample, tmp_path / "report.json", bootstrap_repeats=100)


def test_evaluate_sample_rejects_modified_sampling_design_but_allows_labels(tmp_path):
    values = np.zeros((256, 256), dtype=np.uint8)
    block = 32
    for row in range(0, 256, block):
        for col in range(0, 256, block):
            values[row:row + block, col:col + block] = (
                1 if ((row // block + col // block) % 2) else 0
            )
    raster = write_prediction(tmp_path / "prediction.tif", values)
    sample = tmp_path / "sample.csv"
    prepare_sample(raster, sample, block_size=block, max_blocks_per_class=30, random_state=29)

    with sample.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = reader.fieldnames
    for row in rows:
        row["reference_label"] = row["prediction"]
        row["reference_confidence"] = "high"
        row["reference_source"] = "Independent orthophoto, licensed"
        row["reference_date_before"] = "2024-08-15"
        row["reference_date_after"] = "2025-08-15"
        row["interpreter"] = "reviewer-01"

    # Reference annotation is expected to change; sample geometry/design is not.
    with sample.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    report = evaluate_sample(sample, tmp_path / "valid-report.json", bootstrap_repeats=100)
    assert report["sample_design_sha256"]

    rows[0]["x"] = str(float(rows[0]["x"]) + 10.0)
    with sample.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Desenho amostral foi alterado"):
        evaluate_sample(sample, tmp_path / "tampered-report.json", bootstrap_repeats=100)
