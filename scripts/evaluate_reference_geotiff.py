"""Evaluate a cluster-mask GeoTIFF against an aligned reference-label GeoTIFF."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurora_geointelligence.evaluation import evaluate_cluster_rasters


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predicted", required=True, help="Single-band cluster mask GeoTIFF")
    parser.add_argument("--reference", required=True, help="Single-band reference labels GeoTIFF")
    parser.add_argument("--ignore-label", type=int, default=0, help="Reference nodata/class value to ignore (default: 0)")
    parser.add_argument("--output", default="reference_evaluation.json", help="Output JSON path")
    args = parser.parse_args()

    result = evaluate_cluster_rasters(
        args.predicted, args.reference, ignore_label=args.ignore_label
    )
    output = Path(args.output)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"Relatório salvo em: {output.resolve()}")


if __name__ == "__main__":
    main()
