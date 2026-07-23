from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from .models import MunicipalityProfile, PropertyRecord


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS properties (
    canonical_id TEXT PRIMARY KEY,
    source_record_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_url TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    license TEXT NOT NULL,
    attribution TEXT NOT NULL,
    raw_hash TEXT NOT NULL,
    parcel_id TEXT,
    title TEXT,
    description TEXT,
    address TEXT,
    municipality TEXT,
    postal_code TEXT,
    property_type TEXT,
    listing_status TEXT,
    price REAL,
    bedrooms REAL,
    bathrooms REAL,
    living_area_sqft REAL,
    lot_area_sqft REAL,
    latitude REAL,
    longitude REAL,
    geometry_json TEXT,
    attributes_json TEXT NOT NULL,
    searchable_text TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_properties_source ON properties(source_id);
CREATE INDEX IF NOT EXISTS idx_properties_parcel ON properties(parcel_id);
CREATE INDEX IF NOT EXISTS idx_properties_municipality ON properties(municipality);
CREATE INDEX IF NOT EXISTS idx_properties_geo ON properties(latitude, longitude);

CREATE TABLE IF NOT EXISTS municipality_profiles (
    geoid TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    municipality TEXT NOT NULL,
    housing_units INTEGER,
    median_home_value REAL,
    median_gross_rent REAL,
    attributes_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS collection_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,
    records_seen INTEGER NOT NULL DEFAULT 0,
    records_written INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'running',
    error TEXT
);
"""


class PropertyStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "PropertyStore":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def upsert_properties(self, records: Iterable[PropertyRecord]) -> int:
        count = 0
        statement = """
        INSERT INTO properties (
            canonical_id, source_record_id, source_id, source_url, fetched_at,
            license, attribution, raw_hash, parcel_id, title, description,
            address, municipality, postal_code, property_type, listing_status,
            price, bedrooms, bathrooms, living_area_sqft, lot_area_sqft,
            latitude, longitude, geometry_json, attributes_json, searchable_text
        ) VALUES (
            :canonical_id, :source_record_id, :source_id, :source_url, :fetched_at,
            :license, :attribution, :raw_hash, :parcel_id, :title, :description,
            :address, :municipality, :postal_code, :property_type, :listing_status,
            :price, :bedrooms, :bathrooms, :living_area_sqft, :lot_area_sqft,
            :latitude, :longitude, :geometry_json, :attributes_json, :searchable_text
        )
        ON CONFLICT(canonical_id) DO UPDATE SET
            source_record_id=excluded.source_record_id,
            source_id=excluded.source_id,
            source_url=excluded.source_url,
            fetched_at=excluded.fetched_at,
            license=excluded.license,
            attribution=excluded.attribution,
            raw_hash=excluded.raw_hash,
            parcel_id=excluded.parcel_id,
            title=excluded.title,
            description=excluded.description,
            address=excluded.address,
            municipality=COALESCE(excluded.municipality, properties.municipality),
            postal_code=COALESCE(excluded.postal_code, properties.postal_code),
            property_type=COALESCE(excluded.property_type, properties.property_type),
            listing_status=COALESCE(excluded.listing_status, properties.listing_status),
            price=COALESCE(excluded.price, properties.price),
            bedrooms=COALESCE(excluded.bedrooms, properties.bedrooms),
            bathrooms=COALESCE(excluded.bathrooms, properties.bathrooms),
            living_area_sqft=COALESCE(excluded.living_area_sqft, properties.living_area_sqft),
            lot_area_sqft=COALESCE(excluded.lot_area_sqft, properties.lot_area_sqft),
            latitude=COALESCE(excluded.latitude, properties.latitude),
            longitude=COALESCE(excluded.longitude, properties.longitude),
            geometry_json=COALESCE(excluded.geometry_json, properties.geometry_json),
            attributes_json=excluded.attributes_json,
            searchable_text=excluded.searchable_text
        """
        with self.connection:
            for record in records:
                payload = record.to_dict()
                provenance = payload.pop("provenance")
                payload.update(provenance)
                payload["geometry_json"] = json.dumps(payload.pop("geometry"), ensure_ascii=False)
                payload["attributes_json"] = json.dumps(
                    payload.pop("attributes"), ensure_ascii=False, default=str
                )
                payload["searchable_text"] = record.searchable_text()
                self.connection.execute(statement, payload)
                count += 1
        return count

    def upsert_municipality_profiles(self, profiles: Iterable[MunicipalityProfile]) -> int:
        count = 0
        statement = """
        INSERT INTO municipality_profiles (
            geoid, source_id, municipality, housing_units, median_home_value,
            median_gross_rent, attributes_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(geoid) DO UPDATE SET
            source_id=excluded.source_id,
            municipality=excluded.municipality,
            housing_units=excluded.housing_units,
            median_home_value=excluded.median_home_value,
            median_gross_rent=excluded.median_gross_rent,
            attributes_json=excluded.attributes_json
        """
        with self.connection:
            for profile in profiles:
                self.connection.execute(
                    statement,
                    (
                        profile.geoid,
                        profile.source_id,
                        profile.municipality,
                        profile.housing_units,
                        profile.median_home_value,
                        profile.median_gross_rent,
                        json.dumps(profile.attributes, ensure_ascii=False),
                    ),
                )
                count += 1
        return count

    def iter_properties(self, *, require_text: bool = True) -> Iterator[dict[str, Any]]:
        where = "WHERE searchable_text <> ''" if require_text else ""
        rows = self.connection.execute(f"SELECT * FROM properties {where} ORDER BY canonical_id")
        for row in rows:
            yield dict(row)

    def count_properties(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM properties").fetchone()[0])

