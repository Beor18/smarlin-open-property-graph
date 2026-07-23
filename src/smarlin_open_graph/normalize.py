from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

from .models import PropertyRecord, Provenance


MUNICIPALITY_ALIASES = {
    "mayaguez": "Mayagüez",
    "catano": "Cataño",
    "canovanas": "Canóvanas",
    "rincon": "Rincón",
    "anascó": "Añasco",
    "anasco": "Añasco",
}


def fold_text(value: str | None) -> str:
    value = value or ""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).casefold().strip()


def normalize_whitespace(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def normalize_municipality(value: str | None) -> str | None:
    clean = normalize_whitespace(value)
    if not clean:
        return None
    folded = fold_text(clean)
    return MUNICIPALITY_ALIASES.get(folded, clean.title())


def stable_hash(payload: Any) -> str:
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def canonical_property_id(
    *,
    parcel_id: str | None,
    source_id: str,
    source_record_id: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> str:
    if parcel_id:
        return f"pr:parcel:{fold_text(parcel_id).replace(' ', '')}"
    if latitude is not None and longitude is not None:
        return f"pr:geo:{latitude:.6f}:{longitude:.6f}"
    return f"pr:source:{source_id}:{source_record_id}"


def centroid_from_polygon(geometry: dict[str, Any] | None) -> tuple[float | None, float | None]:
    if not geometry or geometry.get("type") not in {"Polygon", "MultiPolygon"}:
        return None, None
    coordinates = geometry.get("coordinates") or []
    if geometry["type"] == "MultiPolygon":
        coordinates = coordinates[0] if coordinates else []
    ring = coordinates[0] if coordinates else []
    points = [(float(x), float(y)) for x, y, *_ in ring if x is not None and y is not None]
    if not points:
        return None, None
    longitude = sum(point[0] for point in points) / len(points)
    latitude = sum(point[1] for point in points) / len(points)
    return latitude, longitude


def property_from_arcgis_feature(feature: dict[str, Any], source: dict[str, Any]) -> PropertyRecord:
    properties = feature.get("properties") or feature.get("attributes") or {}
    geometry = feature.get("geometry")
    source_record_id = str(
        properties.get("OBJECTID")
        or properties.get("GLOBALID")
        or properties.get("NUM_CATASTRO")
        or stable_hash(feature)[:20]
    )
    parcel_id = normalize_whitespace(
        str(properties.get("NUM_CATASTRO") or properties.get("OLDPID") or "")
    )
    latitude, longitude = centroid_from_polygon(geometry)
    raw_hash = stable_hash(feature)
    canonical_id = canonical_property_id(
        parcel_id=parcel_id,
        source_id=source["id"],
        source_record_id=source_record_id,
        latitude=latitude,
        longitude=longitude,
    )
    description = normalize_whitespace(properties.get("DESC_"))
    return PropertyRecord(
        canonical_id=canonical_id,
        source_record_id=source_record_id,
        parcel_id=parcel_id,
        title=f"Parcela {parcel_id}" if parcel_id else "Parcela en Puerto Rico",
        description=description,
        latitude=latitude,
        longitude=longitude,
        geometry=geometry,
        attributes=properties,
        provenance=Provenance(
            source_id=source["id"],
            source_url=source["url"],
            license=source.get("license", ""),
            attribution=source.get("attribution", ""),
            raw_hash=raw_hash,
        ),
    )
