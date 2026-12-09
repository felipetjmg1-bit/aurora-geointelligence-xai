#!/usr/bin/env python3
"""Prepare and evaluate an independent, spatially distributed reference sample.

This tool never labels samples. A qualified interpreter must review independent
reference imagery or field evidence and complete the CSV before evaluation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS as PyprojCRS
from rasterio.windows import Window

FIELDS = [
    "sample_id", "prediction", "reference_label", "reference_confidence",
    "reference_source", "reference_date_before", "reference_date_after", "interpreter", "notes",
    "pixel_row", "pixel_col", "x", "y", "crs", "block_id",
    "stratum_population_pixels", "stratum_blocks", "sampled_blocks",
    "design_weight",
]

# Immutable fields defining the probability sample.
DESIGN_FIELDS = (
    "sample_id", "prediction", "pixel_row", "pixel_col", "x", "y", "crs",
    "block_id", "stratum_population_pixels", "stratum_blocks",
    "sampled_blocks", "design_weight",
)


def sample_design_fingerprint(records: list[dict]) -> str:
    canonical = [
        {field: str(record.get(field, "")) for field in DESIGN_FIELDS}
        for record in sorted(records, key=lambda item: str(item.get("sample_id", "")))
    ]
    payload = json.dumps(
        canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()



def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_sample(
    raster_path: str | Path,
    output_csv: str | Path,
    *,
    band: int = 1,
    block_size: int = 256,
    max_blocks_per_class: int = 200,
    random_state: int = 20261206,
) -> dict:
    """Select one random pixel per sampled spatial block and prediction class.

    Blocks are sampled without replacement within each predicted class. For a
    sampled block, one valid pixel is selected uniformly from that class.
    The Horvitz-Thompson expansion weight is N_hb * B_h / k_h, where N_hb is
    the number of class-h pixels in block b, B_h is the number of eligible
    blocks containing class h, and k_h is the number of sampled blocks.
    """
    raster_path, output_csv = Path(raster_path), Path(output_csv)
    if block_size < 32:
        raise ValueError("block_size deve ser >= 32 pixels.")
    if max_blocks_per_class < 30:
        raise ValueError("max_blocks_per_class deve ser >= 30 para permitir inferência por classe.")
    rng = np.random.default_rng(random_state)
    candidates: dict[int, list[dict]] = {0: [], 1: []}

    with rasterio.open(raster_path) as src:
        if src.count < band or band < 1:
            raise ValueError("A banda solicitada não existe no raster.")
        if src.crs is None:
            raise ValueError("O raster de predição precisa declarar CRS.")
        if src.crs.is_geographic:
            raise ValueError("Use uma grade projetada em metros para amostragem espacial.")
        axes = PyprojCRS.from_user_input(src.crs).axis_info[:2]
        if len(axes) < 2 or any(
            not math.isclose(float(axis.unit_conversion_factor or 0), 1.0, rel_tol=1e-6)
            for axis in axes
        ):
            raise ValueError("O CRS projetado precisa usar metros nos dois eixos.")
        for row in range(0, src.height, block_size):
            for col in range(0, src.width, block_size):
                window = Window(
                    col, row, min(block_size, src.width - col),
                    min(block_size, src.height - row),
                )
                values = src.read(band, window=window, masked=True)
                array = values.filled(255)
                valid_mask = ~np.ma.getmaskarray(values)
                block_id = f"{row // block_size}:{col // block_size}"
                for predicted_class in (0, 1):
                    positions = np.argwhere(valid_mask & (array == predicted_class))
                    count = int(len(positions))
                    if not count:
                        continue
                    chosen = positions[int(rng.integers(0, count))]
                    candidates[predicted_class].append({
                        "block_id": block_id,
                        "population": count,
                        "row": row + int(chosen[0]),
                        "col": col + int(chosen[1]),
                    })

        width, height = src.width, src.height
        transform, crs = src.transform, str(src.crs)
        raster_hash = sha256(raster_path)

    rows_out = []
    design_summary = {}
    sample_index = 0
    for predicted_class in (0, 1):
        eligible = candidates[predicted_class]
        block_count = len(eligible)
        if block_count == 0:
            design_summary[str(predicted_class)] = {
                "eligible_blocks": 0, "sampled_blocks": 0, "population_pixels": 0
            }
            continue
        sample_count = min(max_blocks_per_class, block_count)
        selected_indices = rng.choice(block_count, size=sample_count, replace=False)
        population_total = sum(item["population"] for item in eligible)
        for index in sorted(int(x) for x in selected_indices):
            item = eligible[index]
            row, col = item["row"], item["col"]
            x, y = transform * (col + 0.5, row + 0.5)
            sample_index += 1
            rows_out.append({
                "sample_id": f"AUR-{sample_index:05d}",
                "prediction": predicted_class,
                "reference_label": "",
                "reference_confidence": "",
                "reference_source": "",
                "reference_date_before": "",
                "reference_date_after": "",
                "interpreter": "",
                "notes": "",
                "pixel_row": row,
                "pixel_col": col,
                "x": f"{x:.3f}",
                "y": f"{y:.3f}",
                "crs": crs,
                "block_id": item["block_id"],
                "stratum_population_pixels": item["population"],
                "stratum_blocks": block_count,
                "sampled_blocks": sample_count,
                "design_weight": f"{item['population'] * block_count / sample_count:.8f}",
            })
        design_summary[str(predicted_class)] = {
            "eligible_blocks": block_count,
            "sampled_blocks": sample_count,
            "population_pixels": population_total,
            "estimated_population_from_weights": sum(
                float(r["design_weight"]) for r in rows_out
                if int(r["prediction"]) == predicted_class
            ),
        }

    if any(design_summary[str(cls)]["sampled_blocks"] == 0 for cls in (0, 1)):
        raise ValueError("A máscara precisa conter pixels válidos das duas classes 0 e 1.")
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows_out)

    design = {
        "schema_version": "1.0.0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "sampling_method": "stratified two-stage spatial-block sample; one random pixel per sampled block and predicted class",
        "prediction_raster": {
            "file_name": raster_path.name,
            "sha256": raster_hash,
            "width": width,
            "height": height,
            "crs": crs,
            "band": band,
        },
        "block_size_pixels": block_size,
        "max_blocks_per_predicted_class": max_blocks_per_class,
        "random_state": random_state,
        "strata": design_summary,
        "sample_count": len(rows_out),
        "sample_design_sha256": sample_design_fingerprint(rows_out),
        "design_fingerprint_fields": list(DESIGN_FIELDS),
        "labeling_warning": (
            "No reference labels were generated. Interpret every point using independent, "
            "date-appropriate higher-resolution imagery or field evidence. Do not use the "
            "same map/product being evaluated as reference truth."
        ),
        "weight_definition": "N_hb * B_h / k_h; area-expansion weight for each sampled pixel",
    }
    sidecar = output_csv.with_suffix(output_csv.suffix + ".design.json")
    sidecar.write_text(json.dumps(design, ensure_ascii=False, indent=2), encoding="utf-8")
    return design


def _metrics(counts: dict[str, float]) -> dict:
    tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and precision + recall else None
    )
    iou = tp / (tp + fp + fn) if tp + fp + fn else None
    total = tp + fp + fn + tn
    return {
        "precision_user_accuracy_change": precision,
        "recall_producer_accuracy_change": recall,
        "f1_change": f1,
        "iou_change": iou,
        "overall_accuracy": (tp + tn) / total if total else None,
        "balanced_accuracy": (
            ((tp / (tp + fn)) + (tn / (tn + fp))) / 2
            if tp + fn and tn + fp else None
        ),
    }


def evaluate_sample(
    sample_csv: str | Path,
    output_json: str | Path,
    *,
    bootstrap_repeats: int = 2000,
    random_state: int = 20261206,
) -> dict:
    """Estimate area-weighted binary accuracy and stratified block-bootstrap CIs."""
    if bootstrap_repeats < 100:
        raise ValueError("bootstrap_repeats deve ser >= 100.")
    sample_csv, output_json = Path(sample_csv), Path(output_json)
    with sample_csv.open(newline="", encoding="utf-8-sig") as stream:
        records = list(csv.DictReader(stream))
    if not records:
        raise ValueError("A amostra está vazia.")
    required = set(FIELDS)
    if not required.issubset(records[0]):
        raise ValueError("CSV não corresponde ao modelo de amostragem Aurora.")

    seen = set()
    valid = []
    uncertain = 0
    for row in records:
        sample_id = row["sample_id"].strip()
        if not sample_id or sample_id in seen:
            raise ValueError("sample_id vazio ou duplicado.")
        seen.add(sample_id)
        label = row["reference_label"].strip().upper()
        if label in ("", "U", "UNCERTAIN"):
            uncertain += 1
            continue
        if label not in ("0", "1"):
            raise ValueError(f"Rótulo inválido em {sample_id}; use 0, 1 ou U.")
        if row["reference_confidence"].strip().lower() not in ("high", "medium"):
            raise ValueError(f"Confiança precisa ser high ou medium em {sample_id}; casos low devem ser U.")
        if (
            not row["reference_source"].strip()
            or not row["reference_date_before"].strip()
            or not row["reference_date_after"].strip()
            or not row["interpreter"].strip()
        ):
            raise ValueError(
                f"Proveniência incompleta em {sample_id}: fonte, datas antes/depois e intérprete são obrigatórios."
            )
        try:
            date_before = date.fromisoformat(row["reference_date_before"].strip())
            date_after = date.fromisoformat(row["reference_date_after"].strip())
        except ValueError as exc:
            raise ValueError(f"As datas de referência devem usar YYYY-MM-DD em {sample_id}.") from exc
        if date_after <= date_before:
            raise ValueError(f"A data de referência posterior deve ser posterior à anterior em {sample_id}.")
        if not row["block_id"].strip():
            raise ValueError(f"block_id vazio em {sample_id}.")
        prediction = int(row["prediction"])
        if prediction not in (0, 1):
            raise ValueError(f"Predição inválida em {sample_id}.")
        weight = float(row["design_weight"])
        if not math.isfinite(weight) or weight <= 0:
            raise ValueError(f"Peso amostral inválido em {sample_id}.")
        valid.append({
            "sample_id": sample_id,
            "prediction": prediction,
            "reference": int(label),
            "weight": weight,
            "block_id": row["block_id"],
        })

    if not valid:
        raise ValueError("Nenhuma amostra rotulada com confiança alta/média e proveniência completa.")
    sidecar = sample_csv.with_suffix(sample_csv.suffix + ".design.json")
    if not sidecar.exists():
        raise ValueError("Arquivo de desenho amostral ausente; gere a amostra com o comando prepare.")
    design = json.loads(sidecar.read_text(encoding="utf-8"))
    if design.get("sample_count") != len(records):
        raise ValueError("A quantidade de linhas do CSV não corresponde ao desenho amostral registrado.")
    expected_fingerprint = design.get("sample_design_sha256")
    if not expected_fingerprint:
        raise ValueError("Desenho amostral sem fingerprint; gere novamente a amostra com esta versão.")
    if sample_design_fingerprint(records) != expected_fingerprint:
        raise ValueError("Desenho amostral foi alterado: coordenadas, classes, blocos ou pesos divergentes.")
    strata = {0: [], 1: []}
    for row in valid:
        strata[row["prediction"]].append(row)
    if any(len(strata[c]) < 2 for c in (0, 1)):
        raise ValueError("São necessárias pelo menos duas amostras válidas em cada estrato de predição.")

    def counts_for(rows):
        result = {"tp": 0.0, "fp": 0.0, "fn": 0.0, "tn": 0.0}
        for row in rows:
            p, ref, w = row["prediction"], row["reference"], row["weight"]
            key = "tp" if p == 1 and ref == 1 else "fp" if p == 1 else "fn" if ref == 1 else "tn"
            result[key] += w
        return result

    counts = counts_for(valid)
    metrics = _metrics(counts)
    rng = np.random.default_rng(random_state)
    bootstrap_values = {key: [] for key in metrics}
    for _ in range(bootstrap_repeats):
        replicate = []
        for predicted_class in (0, 1):
            group = strata[predicted_class]
            selected = rng.integers(0, len(group), size=len(group))
            replicate.extend(group[int(i)] for i in selected)
        values = _metrics(counts_for(replicate))
        for key, value in values.items():
            if value is not None and math.isfinite(value):
                bootstrap_values[key].append(float(value))

    confidence_intervals = {}
    for key, values in bootstrap_values.items():
        confidence_intervals[key] = (
            {
                "lower_95": float(np.percentile(values, 2.5)),
                "upper_95": float(np.percentile(values, 97.5)),
                "valid_replicates": len(values),
            } if values else None
        )

    sampled_blocks = {
        str(c): len({row["block_id"] for row in strata[c]}) for c in (0, 1)
    }
    warnings = []
    if any(value < 30 for value in sampled_blocks.values()):
        warnings.append("Menos de 30 blocos amostrados em pelo menos um estrato; intervalos e inferência devem ser tratados como exploratórios.")
    if uncertain:
        warnings.append(f"{uncertain} amostras foram marcadas como incertas/não rotuladas e excluídas; investigar possível viés de não resposta.")
    report = {
        "schema_version": "1.0.0",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "area_weighted_stratified_reference_sample_with_spatial_block_bootstrap",
        "sample_csv": sample_csv.name,
        "sample_csv_sha256": sha256(sample_csv),
        "sampling_design_sha256": sha256(sidecar),
        "sample_design_sha256": design.get("sample_design_sha256"),
        "prediction_raster": design.get("prediction_raster"),
        "sampling_design": {
            "method": design.get("sampling_method"),
            "block_size_pixels": design.get("block_size_pixels"),
            "random_state": design.get("random_state"),
            "strata": design.get("strata"),
        },
        "sampled_records": len(records),
        "evaluated_records": len(valid),
        "excluded_uncertain_or_unlabeled": uncertain,
        "reference_sources": sorted({row["reference_source"].strip() for row in records if row["reference_source"].strip()}),
        "reference_date_pairs": sorted({
            (row["reference_date_before"].strip(), row["reference_date_after"].strip())
            for row in records
            if row["reference_date_before"].strip() and row["reference_date_after"].strip()
        }),
        "sampled_spatial_blocks_by_prediction_stratum": sampled_blocks,
        "weighted_confusion_matrix_area_expansion": counts,
        "metrics": metrics,
        "confidence_intervals_95_stratified_block_bootstrap": confidence_intervals,
        "bootstrap": {"repeats": bootstrap_repeats, "random_state": random_state},
        "interpretation": (
            "Estimates apply only to the mapped area, dates, classes, sensor and frozen prediction "
            "represented by this sample. They do not establish transfer to other municipalities or years."
        ),
        "warnings": warnings,
        "limitations": [
            "Validity depends on a probability sample and correct design weights.",
            "Reference labels must be independently interpreted and temporally appropriate.",
            "Bootstrap intervals do not correct systematic reference-label errors or poor reference imagery.",
            "The sampling design does not itself prove model validity or causal land-cover change.",
        ],
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description="Amostragem e avaliação independente do Aurora GeoIntelligence.")
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="Gera pontos de amostra sem rótulos.")
    prepare.add_argument("prediction_raster")
    prepare.add_argument("output_csv")
    prepare.add_argument("--band", type=int, default=1)
    prepare.add_argument("--block-size", type=int, default=256)
    prepare.add_argument("--max-blocks-per-class", type=int, default=200)
    prepare.add_argument("--seed", type=int, default=20261206)
    evaluate = sub.add_parser("evaluate", help="Calcula métricas após rotulagem independente.")
    evaluate.add_argument("sample_csv")
    evaluate.add_argument("output_json")
    evaluate.add_argument("--bootstrap-repeats", type=int, default=2000)
    evaluate.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare_sample(
            args.prediction_raster, args.output_csv, band=args.band,
            block_size=args.block_size, max_blocks_per_class=args.max_blocks_per_class,
            random_state=args.seed,
        )
    else:
        result = evaluate_sample(
            args.sample_csv, args.output_json,
            bootstrap_repeats=args.bootstrap_repeats, random_state=args.seed,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
