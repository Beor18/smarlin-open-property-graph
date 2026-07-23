from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..http import JsonFetcher
from ..models import PropertyRecord
from ..normalize import property_from_arcgis_feature
from ..policy import validate_source_config


class ArcGISParcelSource:
    """Paginated ArcGIS Feature/MapServer collector.

    It requests GeoJSON in EPSG:4326 and does not attempt to bypass server
    limits. `fetch_json` is injected to make network behavior testable.
    """

    def __init__(self, source: dict[str, Any], fetch_json: JsonFetcher) -> None:
        validate_source_config(source)
        self.source = source
        self.fetch_json = fetch_json

    def iter_records(
        self,
        *,
        page_size: int = 500,
        max_records: int | None = None,
    ) -> Iterator[PropertyRecord]:
        offset = 0
        emitted = 0
        while True:
            requested = page_size
            if max_records is not None:
                requested = min(requested, max_records - emitted)
                if requested <= 0:
                    return
            payload = self.fetch_json(
                self.source["url"],
                {
                    "where": "1=1",
                    "outFields": "*",
                    "returnGeometry": "true",
                    "f": "geojson",
                    "outSR": 4326,
                    "resultOffset": offset,
                    "resultRecordCount": requested,
                    "orderByFields": "OBJECTID",
                },
            )
            if not isinstance(payload, dict):
                raise ValueError("ArcGIS response must be an object")
            if payload.get("error"):
                raise RuntimeError(f"ArcGIS error: {payload['error']}")
            features = payload.get("features") or []
            for feature in features:
                yield property_from_arcgis_feature(feature, self.source)
                emitted += 1
            if len(features) < requested:
                return
            offset += len(features)

