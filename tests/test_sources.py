from __future__ import annotations

import unittest

from smarlin_open_graph.policy import CollectionBlocked, evaluate_scrape_url
from smarlin_open_graph.sources.arcgis import ArcGISParcelSource
from smarlin_open_graph.sources.jsonld import JsonLdListingSource


SOURCE = {
    "id": "test",
    "name": "Test",
    "kind": "arcgis_parcels",
    "url": "https://example.test/query",
    "enabled": True,
    "access_mode": "official_api",
    "terms_status": "public_endpoint_reviewed",
    "license": "test",
    "attribution": "test",
}


class SourceTests(unittest.TestCase):
    def test_arcgis_pagination(self) -> None:
        calls: list[int] = []

        def fetch(_: str, params: dict):
            offset = int(params["resultOffset"])
            calls.append(offset)
            features = []
            if offset < 2:
                features = [
                    {
                        "type": "Feature",
                        "properties": {"OBJECTID": offset + 1, "NUM_CATASTRO": f"P-{offset + 1}"},
                        "geometry": None,
                    }
                ]
            return {"features": features}

        collector = ArcGISParcelSource(SOURCE, fetch)
        records = list(collector.iter_records(page_size=1))
        self.assertEqual([record.parcel_id for record in records], ["P-1", "P-2"])
        self.assertEqual(calls, [0, 1, 2])

    def test_robots_policy_blocks_disallowed_path(self) -> None:
        decision = evaluate_scrape_url(
            "https://example.test/private/listing",
            "SmarlinBot",
            terms_approved=True,
            robots_text="User-agent: *\nDisallow: /private/",
        )
        self.assertFalse(decision.allowed)

    def test_jsonld_listing(self) -> None:
        source = {
            **SOURCE,
            "kind": "public_html_jsonld",
            "terms_approved": True,
            "access_mode": "open_license",
            "terms_status": "approved",
        }
        html = """
        <script type="application/ld+json">
        {
          "@type": "House",
          "@id": "house-1",
          "name": "Casa frente al mar",
          "description": "Tres habitaciones",
          "address": {"streetAddress": "1 Calle Mar", "addressLocality": "Rincon"},
          "geo": {"latitude": 18.3, "longitude": -67.2},
          "offers": {"price": "325000", "availability": "InStock"}
        }
        </script>
        """
        collector = JsonLdListingSource(
            source,
            user_agent="SmarlinBot",
            fetch_text=lambda _: html,
            fetch_robots=lambda _: "User-agent: *\nAllow: /",
        )
        records = collector.collect_page("https://example.test/property/1")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].municipality, "Rincón")
        self.assertEqual(records[0].price, 325000)

    def test_jsonld_requires_terms_approval(self) -> None:
        source = {
            **SOURCE,
            "kind": "public_html_jsonld",
            "access_mode": "open_license",
            "terms_status": "approved",
        }
        with self.assertRaises(CollectionBlocked):
            JsonLdListingSource(
                source,
                user_agent="SmarlinBot",
                fetch_text=lambda _: "",
                fetch_robots=lambda _: "",
            )


if __name__ == "__main__":
    unittest.main()

