from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..http import JsonFetcher
from ..models import MunicipalityProfile
from ..policy import validate_source_config


class CensusMunicipalitySource:
    VARIABLES = {
        "B25001_001E": "housing_units",
        "B25077_001E": "median_home_value",
        "B25064_001E": "median_gross_rent",
    }

    def __init__(self, source: dict[str, Any], fetch_json: JsonFetcher) -> None:
        validate_source_config(source)
        self.source = source
        self.fetch_json = fetch_json

    @staticmethod
    def _number(value: str | None) -> float | None:
        if value in {None, "", "-666666666", "-999999999"}:
            return None
        try:
            return float(value)
        except ValueError:
            return None

    def iter_profiles(self) -> Iterator[MunicipalityProfile]:
        fields = ["NAME", *self.VARIABLES]
        payload = self.fetch_json(
            self.source["url"],
            {
                "get": ",".join(fields),
                "for": "county:*",
                "in": "state:72",
            },
        )
        if not isinstance(payload, list) or len(payload) < 2:
            raise ValueError("Unexpected Census API response")
        headers = payload[0]
        for row in payload[1:]:
            values = dict(zip(headers, row, strict=False))
            name = values.get("NAME", "").split(",", 1)[0].removesuffix(" Municipio").strip()
            yield MunicipalityProfile(
                source_id=self.source["id"],
                geoid=f"72{values.get('county', '')}",
                municipality=name,
                housing_units=int(self._number(values.get("B25001_001E")) or 0),
                median_home_value=self._number(values.get("B25077_001E")),
                median_gross_rent=self._number(values.get("B25064_001E")),
                attributes={"raw": values},
            )

