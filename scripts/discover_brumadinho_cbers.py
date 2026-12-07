#!/usr/bin/env python3
"""Discover independent CBERS-4A/WPM reference imagery for Brumadinho.

Only catalog metadata is inventoried. This module never downloads raster assets,
creates labels, or claims scientific validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aurora_geointelligence.security import validate_public_https_url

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
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 30
MAX_PAGES = 20
ALLOWED_HOSTS = (
    "data.inpe.br",
    ".inpe.br",
    "servicodados.ibge.gov.br",
    ".ibge.gov.br",
)


def _validate_url(url: str) -> str:
    """Apply the shared HTTPS, host allowlist and public-DNS SSRF policy."""
    return validate_public_https_url(url, allowed_hosts=ALLOWED_HOSTS)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects outside the same explicitly approved public host set."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        _validate_url(new_url)
        return super().redirect_request(
            request, response, code, message, headers, new_url
        )


def request_json(
    url: str,
    payload: dict[str, Any] | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Fetch bounded JSON from an allowlisted HTTPS endpoint."""
    safe_url = _validate_url(url)
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/geo+json, application/json",
        "User-Agent": USER_AGENT,
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        safe_url,
        data=body,
        headers=headers,
        method="POST" if body is not None else "GET",
    )
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    try:
        with opener.open(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Do not include request headers, credentials or response bodies in errors.
        raise RuntimeError(
            f"Falha de comunicação com a fonte autorizada ({type(exc).__name__})."
        ) from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Resposta do catálogo excede o limite de 10 MiB.")
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("A fonte retornou JSON inválido.") from exc
    if not isinstance(document, dict):
        raise ValueError("A resposta JSON deve ser um objeto.")
    return document


def geometry_from_ibge(document: dict[str, Any]) -> dict[str, Any]:
    """Extract a polygon geometry from the official IBGE GeoJSON response."""
    if document.get("type") == "FeatureCollection":
        features = document.get("features") or []
        if not features:
            raise ValueError("IBGE retornou FeatureCollection sem feições.")
        geometry = features[0].get("geometry")
    elif document.get("type") == "Feature":
        geometry = document.get("geometry")
    elif document.get("type") in {"Polygon", "MultiPolygon"}:
        geometry = document
    else:
        geometry = None
    if not isinstance(geometry, dict) or geometry.get("type") not in {
        "Polygon", "MultiPolygon"
    }:
        raise ValueError("Formato GeoJSON de limite municipal não reconhecido.")
    if not geometry.get("coordinates"):
        raise ValueError("Geometria municipal sem coordenadas.")
    return geometry


def candidate_collections(
    collections: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Select CBERS-4A/WPM L4-DN or fused/PCA collections."""
    found = []
    for collection in collections:
        collection_id = str(collection.get("id", "")).upper()
        title = str(collection.get("title", "")).upper()
        description = str(collection.get("description", "")).upper()
        combined = " ".join((collection_id, title, description))
        is_cbers_wpm = "CBERS-4A" in combined and "WPM" in combined
        is_relevant_product = any(
            marker in combined
            for marker in ("FUSION", "PCA", "L4-DN", "LEVEL-4-DN")
        )
        if is_cbers_wpm and is_relevant_product:
            found.append(collection)
    return sorted(found, key=lambda item: str(item.get("id", "")))


def summarize_item(
    item: dict[str, Any], collection_id: str, year: str
) -> dict[str, Any]:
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


def search_collection(
    collection_id: str,
    geometry: dict[str, Any],
    interval: str,
    token: str | None,
) -> list[dict[str, Any]]:
    payload: dict[str, Any] | None = {
        "collections": [collection_id],
        "intersects": geometry,
        "datetime": interval,
        "limit": 100,
    }
    url = f"{STAC_ROOT}/search"
    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _ in range(MAX_PAGES):
        page = request_json(url, payload, token)
        features = page.get("features", [])
        if not isinstance(features, list):
            raise ValueError("Resposta STAC contém uma lista de feições inválida.")
        for item in features:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id", ""))
            if item_id and item_id not in seen:
                seen.add(item_id)
                results.append(item)
        links = page.get("links", [])
        next_link = next(
            (
                link for link in links
                if isinstance(link, dict) and link.get("rel") == "next"
            ),
            None,
        )
        if not next_link:
            return results
        url = _validate_url(str(next_link.get("href", "")))
        method = str(next_link.get("method", "GET")).upper()
        if method not in {"GET", "POST"}:
            raise ValueError("Método de paginação STAC não permitido.")
        next_body = next_link.get("body")
        if method == "POST":
            if not isinstance(next_body, dict):
                raise ValueError("Corpo da próxima página STAC inválido.")
            payload = next_body
        else:
            payload = None
    raise ValueError(f"Catálogo excedeu o limite de {MAX_PAGES} páginas.")


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def discover(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    token = os.environ.get("INPE_BDC_TOKEN")
    report: dict[str, Any] = {
        "schema_version": "1.1.0",
        "source": STAC_ROOT,
        "boundary_source": IBGE_BOUNDARY,
        "study_area": "Brumadinho, Minas Gerais, Brazil",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "independent_visual_reference_scene_discovery",
        "downloaded_imagery": False,
        "labels_created": False,
        "status": "REVIEW_REQUIRED",
        "parameters": {
            "date_windows": DATE_WINDOWS,
            "collection_filter": "CBERS-4A/WPM L4-DN or fused/PCA",
            "max_items_per_page": 100,
            "max_pages_per_collection_window": MAX_PAGES,
            "max_response_bytes": MAX_RESPONSE_BYTES,
            "request_timeout_seconds": REQUEST_TIMEOUT_SECONDS,
            "credentials_configured": bool(token),
        },
        "provenance": {
            "catalog_endpoint": STAC_ROOT,
            "boundary_endpoint": IBGE_BOUNDARY,
            "boundary_feature_id": "3109006",
            "geometry_sha256": None,
        },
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
        report["provenance"]["geometry_sha256"] = _canonical_sha256(geometry)
        catalog = request_json(f"{STAC_ROOT}/collections", token=token)
        catalog_collections = catalog.get("collections", [])
        if not isinstance(catalog_collections, list):
            raise ValueError("Catálogo STAC retornou coleções em formato inválido.")
        candidates = candidate_collections(catalog_collections)
        report["collections"] = [
            {
                "id": collection.get("id"),
                "title": collection.get("title"),
                "description": collection.get("description"),
            }
            for collection in candidates
        ]
        for collection in candidates:
            collection_id = str(collection["id"])
            for year, interval in DATE_WINDOWS.items():
                try:
                    items = search_collection(collection_id, geometry, interval, token)
                    report["scenes"].extend(
                        summarize_item(item, collection_id, year) for item in items
                    )
                except (OSError, RuntimeError, ValueError, TypeError) as exc:
                    report["errors"].append(
                        f"{collection_id} {year}: {type(exc).__name__}: {exc}"
                    )
        report["scenes"].sort(
            key=lambda row: (
                row.get("year_window", ""),
                row.get("datetime") or "",
                row.get("item_id") or "",
            )
        )
        if report["errors"]:
            report["status"] = (
                "PARTIAL_RESULTS" if report["scenes"] else "CATALOG_UNAVAILABLE"
            )
        else:
            report["status"] = (
                "SCENES_FOUND" if report["scenes"] else "NO_SCENES_CONFIRMED"
            )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["status"] = "CATALOG_UNAVAILABLE"

    csv_path = output_dir / "inpe_cbers_discovery.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        fields = [
            "year_window", "collection_id", "item_id", "datetime",
            "eo_cloud_cover", "platform",
        ]
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for scene in report["scenes"]:
            writer.writerow({key: scene.get(key) for key in fields})

    report["integrity"] = {
        "algorithm": "SHA-256",
        "csv_file": csv_path.name,
        "csv_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "report_payload_sha256": _canonical_sha256(report),
        "note": (
            "report_payload_sha256 hashes the canonical JSON payload before "
            "the integrity block is added; it is not a digital signature."
        ),
    }
    json_path = output_dir / "inpe_cbers_discovery.json"
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(
        {key: report[key] for key in ("status", "collections", "scenes", "errors")},
        ensure_ascii=False,
        indent=2,
    ))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inventário de cenas CBERS-4A/WPM do INPE sobre Brumadinho."
    )
    parser.add_argument(
        "output_dir", nargs="?", default="artifacts/brumadinho-pilot"
    )
    args = parser.parse_args()
    discover(Path(args.output_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
