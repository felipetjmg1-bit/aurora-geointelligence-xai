import unittest

from scripts.discover_brumadinho_cbers import (
    candidate_collections,
    geometry_from_ibge,
    summarize_item,
)


class TestInpeCbersDiscovery(unittest.TestCase):
    def test_selects_only_fused_cbers4a_wpm_collections(self):
        rows = [
            {"id": "CB4A-WPM-PCA-FUSED-1", "title": "CBERS-4A/WPM fusion"},
            {"id": "CB4A-WFI-L4-SR-1", "title": "CBERS-4A/WFI"},
            {"id": "CB4A-WPM-L4-DN-1", "title": "CBERS-4A/WPM Level-4-DN"},\n            {"id": "CBERS-4A-WPM-L2-DN", "title": "WPM Level-2-DN"},
        ]
        self.assertEqual(
            [x["id"] for x in candidate_collections(rows)],
            ["CB4A-WPM-L4-DN-1", "CB4A-WPM-PCA-FUSED-1"],
        )

    def test_accepts_ibge_feature_collection(self):
        polygon = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}
        result = geometry_from_ibge({
            "type": "FeatureCollection",
            "features": [{"type": "Feature", "properties": {}, "geometry": polygon}],
        })
        self.assertEqual(result, polygon)

    def test_summarizes_item_without_inventing_metadata(self):
        result = summarize_item({
            "id": "scene-1",
            "properties": {"datetime": "2024-06-01T00:00:00Z", "eo:cloud_cover": None},
            "assets": {"visual": {"href": "https://example.org/scene.tif", "type": "image/tiff"}},
        }, "collection-1", "2024")
        self.assertEqual(result["item_id"], "scene-1")
        self.assertIsNone(result["eo_cloud_cover"])
        self.assertEqual(result["assets"]["visual"]["href"], "https://example.org/scene.tif")


if __name__ == "__main__":
    unittest.main()
