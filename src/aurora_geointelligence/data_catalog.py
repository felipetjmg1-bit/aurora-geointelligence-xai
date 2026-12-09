"""Public STAC discovery helpers for Sentinel-2 L2A."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

from .security import validate_public_https_url

EARTH_SEARCH_STAC = "https://earth-search.aws.element84.com/v1/search"
SENTINEL2_COLLECTION = "sentinel-2-c1-l2a"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 30

MAPBIOMAS_SOURCES = {
    "collection": "MapBiomas Brazil Collection 11",
    "period": "1985-2025",
    "earth_engine_asset": "projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3",
    "annual_geotiff_template": "https://storage.googleapis.com/mapbiomas-public/initiatives/brasil/collection11/lulc/coverage/brazil_coverage/brazil_coverage-col11_{year}.tif",
    "downloads_page": "https://brasil.mapbiomas.org/downloads/",
    "methodology_page": "https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/",
}


class _SafeRedirectHandler(HTTPRedirectHandler):
    """Validate redirect targets with the same HTTPS/SSRF policy as the origin."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        validate_public_https_url(new_url)
        return super().redirect_request(
            request, response, code, message, headers, new_url
        )


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def search_sentinel2_l2a(
    bbox: tuple[float, float, float, float],
    start_date: str,
    end_date: str,
    *,
    max_cloud_cover: float = 30.0,
    limit: int = 10,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Search public Earth Search STAC; returns metadata and asset hrefs, not pixels."""
    if len(bbox) != 4:
        raise ValueError("bbox deve conter oeste, sul, leste e norte.")
    west, south, east, north = (float(v) for v in bbox)
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("BBox inválida. Use oeste,sul,leste,norte em graus WGS84.")
    if not 0 <= max_cloud_cover <= 100:
        raise ValueError("Cobertura máxima de nuvens deve estar entre 0 e 100.")
    if not 1 <= limit <= 100:
        raise ValueError("limit deve estar entre 1 e 100.")
    if not 1 <= timeout_seconds <= 120:
        raise ValueError("timeout_seconds deve estar entre 1 e 120.")
    try:
        start = datetime.fromisoformat(start_date).date()
        end = datetime.fromisoformat(end_date).date()
    except ValueError as exc:
        raise ValueError("Datas devem usar YYYY-MM-DD.") from exc
    if end < start:
        raise ValueError("A data final deve ser igual ou posterior à inicial.")

    payload = {
        "collections": [SENTINEL2_COLLECTION],
        "bbox": [west, south, east, north],
        "datetime": (
            f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z"
        ),
        "limit": limit,
        "query": {"eo:cloud_cover": {"lte": max_cloud_cover}},
        "sortby": [{"field": "properties.datetime", "direction": "desc"}],
    }
    safe_endpoint = validate_public_https_url(EARTH_SEARCH_STAC)
    request = Request(
        safe_endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/geo+json",
            "User-Agent": "Aurora-GeoIntelligence-XAI/0.1",
        },
        method="POST",
    )
    opener = build_opener(_SafeRedirectHandler())
    try:
        with opener.open(request, timeout=timeout_seconds) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(
            f"Falha na consulta STAC pública ({type(exc).__name__})."
        ) from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("Resposta STAC excede o limite de 10 MiB.")
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("O catálogo STAC retornou JSON inválido.") from exc
    if not isinstance(result, dict):
        raise ValueError("A resposta STAC deve ser um objeto JSON.")

    features = result.get("features", [])
    if not isinstance(features, list):
        raise ValueError("A resposta STAC contém uma lista de feições inválida.")
    scenes = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        properties = feature.get("properties") or {}
        assets = feature.get("assets") or {}
        selected_assets = {}
        for key in ("red", "nir", "scl", "B04", "B08", "SCL"):
            asset = assets.get(key)
            if asset and asset.get("href"):
                selected_assets[key] = {
                    "href": asset["href"],
                    "type": asset.get("type"),
                    "title": asset.get("title"),
                }
        scenes.append({
            "id": feature.get("id"),
            "datetime": properties.get("datetime"),
            "cloud_cover_percent": properties.get("eo:cloud_cover"),
            "platform": properties.get("platform"),
            "mgrs_tile": properties.get("s2:mgrs_tile"),
            "assets": selected_assets,
            "asset_keys_available": sorted(assets.keys()),
        })
    return {
        "catalog": "Element84 Earth Search STAC",
        "catalog_endpoint": EARTH_SEARCH_STAC,
        "collection": SENTINEL2_COLLECTION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "query": payload,
        "query_sha256": _canonical_sha256(payload),
        "matched_scenes": len(scenes),
        "scenes": scenes,
        "notice": (
            "A busca retorna metadados e links dos assets. Não baixa cenas "
            "nem garante disponibilidade contínua do serviço."
        ),
    }


def mapbiomas_catalog_info() -> dict[str, Any]:
    """Return source identifiers and official documentation links for MapBiomas."""
    return dict(MAPBIOMAS_SOURCES)
