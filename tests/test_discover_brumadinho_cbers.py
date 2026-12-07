from __future__ import annotations

import io
import json
from unittest.mock import MagicMock

import pytest

import scripts.discover_brumadinho_cbers as discovery


def test_selects_l4_dn_and_fused_cbers4a_wpm_collections():
    rows = [
        {"id": "CB4A-WPM-PCA-FUSED-1", "title": "CBERS-4A/WPM fusion"},
        {"id": "CB4A-WFI-L4-SR-1", "title": "CBERS-4A/WFI"},
        {"id": "CB4A-WPM-L4-DN-1", "title": "CBERS-4A/WPM Level-4-DN"},
        {"id": "CBERS-4A-WPM-L2-DN", "title": "WPM Level-2-DN"},
    ]
    assert [item["id"] for item in discovery.candidate_collections(rows)] == [
        "CB4A-WPM-L4-DN-1",
        "CB4A-WPM-PCA-FUSED-1",
    ]


def test_accepts_ibge_feature_collection():
    polygon = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
    }
    document = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {}, "geometry": polygon}
        ],
    }
    assert discovery.geometry_from_ibge(document) == polygon


def test_rejects_empty_or_invalid_ibge_geometry():
    with pytest.raises(ValueError, match="sem feições"):
        discovery.geometry_from_ibge({"type": "FeatureCollection", "features": []})
    with pytest.raises(ValueError, match="não reconhecido"):
        discovery.geometry_from_ibge({"type": "Feature", "geometry": None})


def test_summarizes_item_without_inventing_metadata():
    result = discovery.summarize_item(
        {
            "id": "scene-1",
            "properties": {
                "datetime": "2024-06-01T00:00:00Z",
                "eo:cloud_cover": None,
            },
            "assets": {
                "visual": {
                    "href": "https://example.org/scene.tif",
                    "type": "image/tiff",
                }
            },
        },
        "collection-1",
        "2024",
    )
    assert result["item_id"] == "scene-1"
    assert result["eo_cloud_cover"] is None
    assert result["assets"]["visual"]["href"] == "https://example.org/scene.tif"


def test_request_json_uses_shared_url_validation_and_bounds_response(monkeypatch):
    monkeypatch.setattr(discovery, "_validate_url", lambda url: url)
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        {"ok": True}
    ).encode()
    opener = MagicMock()
    opener.open.return_value = response
    monkeypatch.setattr(discovery.urllib.request, "build_opener", lambda *_: opener)

    assert discovery.request_json("https://data.inpe.br/catalog") == {"ok": True}
    opener.open.assert_called_once()
    assert opener.open.call_args.kwargs["timeout"] == 30


def test_request_json_rejects_oversized_response(monkeypatch):
    monkeypatch.setattr(discovery, "_validate_url", lambda url: url)
    response = MagicMock()
    response.__enter__.return_value.read.return_value = (
        b"x" * (discovery.MAX_RESPONSE_BYTES + 1)
    )
    opener = MagicMock()
    opener.open.return_value = response
    monkeypatch.setattr(discovery.urllib.request, "build_opener", lambda *_: opener)

    with pytest.raises(ValueError, match="10 MiB"):
        discovery.request_json("https://data.inpe.br/catalog")


def test_pagination_rejects_unapproved_hosts(monkeypatch):
    monkeypatch.setattr(
        discovery, "request_json",
        lambda *_args, **_kwargs: {
            "features": [],
            "links": [{"rel": "next", "href": "http://127.0.0.1/latest"}],
        },
    )
    monkeypatch.setattr(
        discovery, "_validate_url",
        lambda url: (_ for _ in ()).throw(ValueError("URL bloqueada")),
    )
    with pytest.raises(ValueError, match="URL bloqueada"):
        discovery.search_collection(
            "collection", {"type": "Polygon", "coordinates": []},
            "2024-01-01/2024-12-31", None,
        )


def test_discover_writes_provenance_and_sha256_without_network(tmp_path, monkeypatch):
    monkeypatch.delenv("INPE_BDC_TOKEN", raising=False)
    polygon = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
    }
    responses = iter(
        [
            {"type": "Feature", "geometry": polygon},
            {"collections": [{"id": "CBERS-4A-WPM-L4-DN"}]},
        ]
    )
    monkeypatch.setattr(discovery, "request_json", lambda *_a, **_k: next(responses))
    monkeypatch.setattr(discovery, "search_collection", lambda *_a, **_k: [])
    report = discovery.discover(tmp_path)

    assert report["status"] == "NO_SCENES_CONFIRMED"
    assert report["parameters"]["date_windows"] == discovery.DATE_WINDOWS
    assert report["provenance"]["geometry_sha256"]
    assert report["integrity"]["algorithm"] == "SHA-256"
    assert len(report["integrity"]["csv_sha256"]) == 64
    saved = json.loads((tmp_path / "inpe_cbers_discovery.json").read_text())
    assert saved["integrity"]["report_payload_sha256"] == report["integrity"]["report_payload_sha256"]
    assert (tmp_path / "inpe_cbers_discovery.csv").is_file()


def test_partial_results_are_not_reported_as_confirmed_empty(tmp_path, monkeypatch):
    polygon = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
    }
    responses = iter([
        {"type": "Feature", "geometry": polygon},
        {"collections": [{"id": "CBERS-4A-WPM-L4-DN"}]},
    ])
    monkeypatch.setattr(discovery, "request_json", lambda *_a, **_k: next(responses))
    monkeypatch.setattr(
        discovery, "search_collection",
        lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("offline")),
    )
    report = discovery.discover(tmp_path)
    assert report["status"] == "CATALOG_UNAVAILABLE"
    assert report["errors"]


def test_inpe_token_is_not_sent_to_ibge_boundary(tmp_path, monkeypatch):
    monkeypatch.setenv("INPE_BDC_TOKEN", "secret-test-token")
    polygon = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]],
    }
    calls = []

    def fake_request(url, payload=None, token=None):
        calls.append((url, token))
        if url == discovery.IBGE_BOUNDARY:
            return {"type": "Feature", "geometry": polygon}
        return {"collections": []}

    monkeypatch.setattr(discovery, "request_json", fake_request)
    report = discovery.discover(tmp_path)
    assert calls[0] == (discovery.IBGE_BOUNDARY, None)
    assert report["parameters"]["credentials_configured"] is True
