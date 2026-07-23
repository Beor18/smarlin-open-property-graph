from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(slots=True)
class Provenance:
    source_id: str
    source_url: str
    fetched_at: str = field(default_factory=utc_now_iso)
    license: str = ""
    attribution: str = ""
    raw_hash: str = ""


@dataclass(slots=True)
class PropertyRecord:
    canonical_id: str
    source_record_id: str
    provenance: Provenance
    parcel_id: str | None = None
    title: str | None = None
    description: str | None = None
    address: str | None = None
    municipality: str | None = None
    postal_code: str | None = None
    property_type: str | None = None
    listing_status: str | None = None
    price: float | None = None
    bedrooms: float | None = None
    bathrooms: float | None = None
    living_area_sqft: float | None = None
    lot_area_sqft: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    geometry: dict[str, Any] | None = None
    attributes: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def searchable_text(self) -> str:
        pieces = [
            self.title,
            self.description,
            self.address,
            self.municipality,
            self.property_type,
            f"precio {self.price:.0f}" if self.price is not None else None,
            f"{self.bedrooms:g} habitaciones" if self.bedrooms is not None else None,
            f"{self.bathrooms:g} baños" if self.bathrooms is not None else None,
        ]
        return " | ".join(str(piece).strip() for piece in pieces if piece)


@dataclass(slots=True)
class MunicipalityProfile:
    source_id: str
    geoid: str
    municipality: str
    housing_units: int | None = None
    median_home_value: float | None = None
    median_gross_rent: float | None = None
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class TrainingPair:
    query: str
    property_id: str
    property_text: str
    label: float
    split: str
    generation_method: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

