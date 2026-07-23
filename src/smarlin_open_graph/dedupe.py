from __future__ import annotations

import math
from difflib import SequenceMatcher
from typing import Any

from .normalize import fold_text


def distance_meters(a: dict[str, Any], b: dict[str, Any]) -> float | None:
    if any(a.get(key) is None or b.get(key) is None for key in ("latitude", "longitude")):
        return None
    lat1, lon1 = math.radians(a["latitude"]), math.radians(a["longitude"])
    lat2, lon2 = math.radians(b["latitude"]), math.radians(b["longitude"])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(h))


def duplicate_score(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Return a conservative 0..1 duplicate score."""
    if a.get("parcel_id") and a.get("parcel_id") == b.get("parcel_id"):
        return 1.0

    address_a, address_b = fold_text(a.get("address")), fold_text(b.get("address"))
    description_a = fold_text(a.get("description") or a.get("searchable_text"))
    description_b = fold_text(b.get("description") or b.get("searchable_text"))
    address_score = SequenceMatcher(None, address_a, address_b).ratio() if address_a and address_b else 0
    text_score = (
        SequenceMatcher(None, description_a[:1000], description_b[:1000]).ratio()
        if description_a and description_b
        else 0
    )
    geo_distance = distance_meters(a, b)
    geo_score = 0.0 if geo_distance is None else max(0.0, 1 - geo_distance / 100)

    price_a, price_b = a.get("price"), b.get("price")
    if price_a and price_b:
        price_score = max(0.0, 1 - abs(price_a - price_b) / max(price_a, price_b))
    else:
        price_score = 0.0

    return 0.4 * address_score + 0.3 * geo_score + 0.2 * text_score + 0.1 * price_score

