#!/usr/bin/env python3
"""Discover independent CBERS-4A/WPM reference imagery for Brumadinho via INPE STAC.

This tool inventories scenes and asset metadata only. It does not download imagery,
create labels, or claim scientific validation.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STAC_ROOT = "https://data.inpe.br/bdc/stac/v1"
IBGE_BOUNDARY = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/municipios/"
    "3109006?formato=application/vnd.geo+json&qualidade=intermediaria"
)
DATE_WINDOWS = {
    "2024": "2024-05-01T00:00:00Z/2024-10-31T23:59:59Z",
    "2025": "2025-05-01T00:00:00Z/2025-10-31T23:59:59Z",
}
USER_AGENT = "Aurora-GeoIntelligence-XAI/0.1 (INPE STAC scene discovery)"


def request_json(url: str, payload: dict[str, Any] | None = None,
                 token: str | None = None) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/geo+json, application/json",
               "User-Agent": USER_AGENT}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        url, data=body, headers=headers,
        method="POST" if body is not None else "GET",
    )
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def geometry_from_ibge(document: dict[str, Any]) -> dict[str, Any]:
    if document.get("type") == "FeatureCollection":
        features = document.get("features") or []
        if not features:
            raise ValueError("IBGE retornou FeatureCollection sem feições.")
        return features[0]["geometry"]
    if document.get("type") == "Feature":
        return document["geometry"]
    if document.get("type") in {"Polygon", "MultiPolygon"}:
        return document
    raise ValueError("Formato GeoJSON de limite municipal não reconhecido.")


def candidate_collections(collections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only CBERS-4A WPM collections suitable for independent visual review."""
    found = []
    for collection in collections:
        collection_id = str(collection.get("id", "")).upper()
        title = str(collection.get("title", "")).upper()
        description = str(collection.get("description", "")).upper()
        combined = " ".join((collection_id, title, description))
        if "CBERS-4A" in combined and "WPM" in combined and (
            "FUSION" in combined or "PCA" in combined
        ):
            found.append(collection)
    return sorted(found, key=lambda item: str(item.get("id", "")))


def summarize_item(item: dict[str, Any], collection_id: str, year: str) -> dict[str, Any]:
    properties = item.get("properties") or {}
    assets = item.get("assets") or {}
    asset_summary = {}
    for key, asset in assets.items():
        asset_summary[key] = {
            "type": asset.get("type"),
            "roles": asset.get("roles", []),
            "title": asset.get("title"),
            "href": asset.get("href"),
        }
    return {
        "year_window": year,
        "collection_id": collection_id,
        "item_id": item.get("id"),
        "datetime": properties.get("datetime"),
        "eo_cloud_cover": properties.get("eo:cloud_cover"),
        "platform": properties.get("platform"),
        "instruments": properties.get("instruments"),
        "assets": asset_summary,
    }


def search_collection(collection_id: str, geometry: dict[str, Any],
                      interval: str, token: str | None) -> list[dict[str, Any]]:
    payload = {
        "collections": [collection_id],
        "intersects": geometry,
        "datetime": interval,
        "limit": 100,
    }
    url = f"{STAC_ROOT}/search"
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _ in range(20):
        page = request_json(url, payload, token)
        for item in page.get("features", []):
            item_id = str(item.get("id", ""))
            if item_id and item_id not in seen:
                seen.add(item_id)
                results.append(item)
        next_link = next(
            (link for link in page.get("links", []) if link.get("rel") == "next"),
            None,
        )
        if not next_link:
            break
        url = next_link.get("href", url)
        method = str(next_link.get("method", "GET")).upper()
        payload = next_link.get("body") if method == "POST" else None
    return results


def discover(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("INPE_BDC_TOKEN")
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "source": STAC_ROOT,
        "boundary_source": IBGE_BOUNDARY,
        "study_area": "Brumadinho, Minas Gerais, Brazil",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "independent_visual_reference_scene_discovery",
        "downloaded_imagery": False,
        "labels_created": False,
        "status": "REVIEW_REQUIRED",
        "collections": [],
        "scenes": [],
        "errors": [],
        "limitations": [
            "Scene discovery is not scientific validation.",
            "CBERS fusion imagery is for independent visual interpretation; it is not a substitute for field reference.",
            "An expert must define the target phenomenon and label samples independently.",
            "Asset access may require an individual INPE BDC token; never commit tokens to the repository.",
        ],
    }
    try:
        boundary_doc = request_json(IBGE_BOUNDARY, token=token)
        geometry = geometry_from_ibge(boundary_doc)
        catalog = request_json(f"{STAC_ROOT}/collections", token=token)
        candidates = candidate_collections(catalog.get("collections", []))
        report["collections"] = [
            {"id": c.get("id"), "title": c.get("title"),
             "description": c.get("description")}
            for c in candidates
        ]
        if not candidates:
            report["errors"].append(
                "Nenhuma coleção CBERS-4A/WPM fusionada/PCA foi identificada no catálogo."
            )
        for collection in candidates:
            collection_id = str(collection["id"])
            for year, interval in DATE_WINDOWS.items():
                try:
                    items = search_collection(collection_id, geometry, interval, token)
                    report["scenes"].extend(
                        summarize_item(item, collection_id, year) for item in items
                    )
                except Exception as exc:  # retain partial discovery if one query fails
                    report["errors"].append(
                        f"{collection_id} {year}: {type(exc).__name__}: {exc}"
                    )
        report["scenes"].sort(
            key=lambda row: (row.get("year_window", ""), row.get("datetime") or "")
        )
        report["status"] = "SCENES_FOUND" if report["scenes"] else "NO_SCENES_CONFIRMED"
    except Exception as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["status"] = "CATALOG_UNAVAILABLE"
    (output_dir / "inpe_cbers_discovery.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (output_dir / "inpe_cbers_discovery.csv").open(
        "w", newline="", encoding="utf-8"
    ) as stream:
        fields = ["year_window", "collection_id", "item_id", "datetime",
                  "eo_cloud_cover", "platform"]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for scene in report["scenes"]:
            writer.writerow({key: scene.get(key) for key in fields})
    print(json.dumps({key: report[key] for key in
                      ("status", "collections", "scenes", "errors")},
                     ensure_ascii=False, indent=2))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inventário de cenas CBERS-4A/WPM do INPE sobre Brumadinho."
    )
    parser.add_argument("output_dir", nargs="?", default="artifacts/brumadinho-pilot")
    args = parser.parse_args()
    discover(Path(args.output_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
