#!/usr/bin/env python3
"""Discover Sentinel-2 L2A scenes intersecting Brumadinho (IBGE 3109006).

This script fetches public metadata only. It does not download satellite pixels,
calculate NDVI, or claim environmental change.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

IBGE_CODE = "3109006"
IBGE_URL = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/municipios/"
    f"{IBGE_CODE}?formato=application/vnd.geo+json&qualidade=intermediaria"
)
STAC_URL = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-c1-l2a"
PERIODS = {
    "2024_dry_season": "2024-05-01T00:00:00Z/2024-10-31T23:59:59Z",
    "2025_dry_season": "2025-05-01T00:00:00Z/2025-10-31T23:59:59Z",
}
MAX_CLOUD = 40.0
MAX_PAIR_CLOUD = 5.0
TIMEOUT = 60


def fetch_json(url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/geo+json, application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method="GET" if data is None else "POST")
    with urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def get_geometry(boundary: dict) -> dict:
    if boundary.get("type") == "FeatureCollection":
        features = boundary.get("features") or []
        if not features:
            raise RuntimeError("IBGE retornou FeatureCollection sem geometria.")
        return features[0]["geometry"]
    if boundary.get("type") == "Feature":
        return boundary["geometry"]
    if boundary.get("type") in {"Polygon", "MultiPolygon"}:
        return boundary
    raise RuntimeError(f"Formato GeoJSON IBGE inesperado: {boundary.get('type')!r}")


def search_period(geometry: dict, interval: str) -> list[dict]:
    payload = {
        "collections": [COLLECTION],
        "intersects": geometry,
        "datetime": interval,
        "limit": 100,
        "query": {"eo:cloud_cover": {"lt": MAX_CLOUD}},
        "sortby": [{"field": "properties.datetime", "direction": "desc"}],
    }
    url = STAC_URL
    items: list[dict] = []
    for _ in range(10):
        page = fetch_json(url, payload)
        items.extend(page.get("features", []))
        next_link = next((link for link in page.get("links", []) if link.get("rel") == "next"), None)
        if not next_link:
            break
        url = next_link["href"]
        if next_link.get("method", "GET").upper() == "POST":
            payload = next_link.get("body", payload)
        else:
            payload = None
    return items


def summarize_item(item: dict) -> dict:
    props = item.get("properties", {})
    assets = item.get("assets", {})
    wanted = ("red", "nir", "scl", "visual", "thumbnail")
    item_id = item.get("id") or ""
    tile_match = re.search(r"_(T\d{2}[A-Z]{3})_", item_id)
    return {
        "id": item_id,
        "datetime": props.get("datetime"),
        "platform": props.get("platform"),
        "instruments": props.get("instruments"),
        "mgrs_tile": props.get("s2:mgrs_tile") or props.get("mgrs:tile") or (tile_match.group(1) if tile_match else None),
        "cloud_cover_scene_percent_as_reported": props.get("eo:cloud_cover"),
        "assets": {
            key: assets[key].get("href")
            for key in wanted
            if key in assets and assets[key].get("href")
        },
    }


def main() -> int:
    boundary = fetch_json(IBGE_URL)
    geometry = get_geometry(boundary)
    result = {
        "study_area": {
            "name": "Brumadinho",
            "ibge_code": IBGE_CODE,
            "boundary_source": IBGE_URL,
            "boundary_crs": "SIRGAS 2000 geographic coordinates (GeoJSON longitude/latitude)",
            "geometry": geometry,
        },
        "catalog": {
            "provider": "Element84 Earth Search",
            "endpoint": STAC_URL,
            "collection": COLLECTION,
            "collection_docs": "https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md",
            "cloud_filter_scene_percent_lt": MAX_CLOUD,
            "note": "Scene-wide cloud cover is a screening field, not AOI-specific cloud fraction.",
        },
        "periods": {},
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "metadata discovery only; no pixel download or environmental inference",
    }
    all_scenes: dict[str, list[dict]] = {}
    for label, interval in PERIODS.items():
        raw = search_period(geometry, interval)
        scenes = [summarize_item(item) for item in raw]
        scenes.sort(
            key=lambda x: (
                x["cloud_cover_scene_percent_as_reported"] if x["cloud_cover_scene_percent_as_reported"] is not None else 100.0,
                x["datetime"] or "",
            )
        )
        all_scenes[label] = scenes
        result["periods"][label] = {
            "interval": interval,
            "scene_count": len(scenes),
            "scenes": scenes[:50],
        }
        print(f"{label}: {len(scenes)} candidate scenes")

    # Metadata-only pairing. Actual cloud/shadow and AOI coverage must be checked on pixels.
    before = all_scenes["2024_dry_season"]
    after = all_scenes["2025_dry_season"]
    pairs = []
    for tile in sorted({s["mgrs_tile"] for s in before + after if s["mgrs_tile"]}):
        before_tile = [s for s in before if s["mgrs_tile"] == tile and s["datetime"]]
        after_tile = [s for s in after if s["mgrs_tile"] == tile and s["datetime"]]
        candidates = []
        for a in before_tile:
            da = datetime.fromisoformat(a["datetime"].replace("Z", "+00:00"))
            cloud_a = a["cloud_cover_scene_percent_as_reported"]
            if cloud_a is None or not 0 <= cloud_a <= MAX_PAIR_CLOUD:
                continue
            for b in after_tile:
                db = datetime.fromisoformat(b["datetime"].replace("Z", "+00:00"))
                cloud_b = b["cloud_cover_scene_percent_as_reported"]
                if cloud_b is None or not 0 <= cloud_b <= MAX_PAIR_CLOUD:
                    continue
                day_gap = abs(da.timetuple().tm_yday - db.timetuple().tm_yday)
                cloud_sum = cloud_a + cloud_b
                candidates.append((day_gap, cloud_sum, a, b))
        if candidates:
            day_gap, cloud_sum, a, b = min(candidates, key=lambda x: (x[0], x[1]))
            pairs.append({
                "mgrs_tile": tile,
                "seasonal_day_of_year_gap": day_gap,
                "2024_candidate": a,
                "2025_candidate": b,
                "selection_note": "only scenes with eo:cloud_cover between 0 and 5 percent; closest seasonal day first, then lowest cloud-cover sum; inspect AOI pixels before acceptance",
            })
    result["candidate_same_tile_pairs"] = pairs
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "brumadinho-sentinel2-scenes.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Manifest: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (HTTPError, URLError, TimeoutError, RuntimeError, KeyError, ValueError) as exc:
        print(f"Discovery failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
