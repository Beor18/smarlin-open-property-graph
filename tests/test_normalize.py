from __future__ import annotations

import unittest

from smarlin_open_graph.normalize import (
    canonical_property_id,
    centroid_from_polygon,
    normalize_municipality,
    property_from_arcgis_feature,
)


class NormalizeTests(unittest.TestCase):
    def test_municipality_alias(self) -> None:
        self.assertEqual(normalize_municipality("MAYAGUEZ"), "Mayagüez")

    def test_canonical_id_prefers_parcel(self) -> None:
        result = canonical_property_id(
            parcel_id="123 456",
            source_id="source",
            source_record_id="7",
        )
        self.assertEqual(result, "pr:parcel:123456")

    def test_polygon_centroid(self) -> None:
        latitude, longitude = centroid_from_polygon(
            {
                "type": "Polygon",
                "coordinates": [[[-67.2, 18.1], [-67.0, 18.1], [-67.0, 18.3], [-67.2, 18.1]]],
            }
        )
        self.assertAlmostEqual(latitude, 18.15)
        self.assertAlmostEqual(longitude, -67.1)

    def test_arcgis_feature_preserves_provenance(self) -> None:
        source = {
            "id": "crim",
            "url": "https://example.test/query",
            "license": "public",
            "attribution": "CRIM",
        }
        record = property_from_arcgis_feature(
            {
                "type": "Feature",
                "properties": {"OBJECTID": 4, "NUM_CATASTRO": "ABC-1", "DESC_": "Residencial"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[-66.1, 18.4], [-66.0, 18.4], [-66.1, 18.4]]],
                },
            },
            source,
        )
        self.assertEqual(record.canonical_id, "pr:parcel:abc-1")
        self.assertEqual(record.provenance.attribution, "CRIM")
        self.assertTrue(record.provenance.raw_hash)


if __name__ == "__main__":
    unittest.main()

