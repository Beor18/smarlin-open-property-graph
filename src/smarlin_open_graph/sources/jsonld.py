from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

from ..models import PropertyRecord, Provenance
from ..normalize import (
    canonical_property_id,
    normalize_municipality,
    normalize_whitespace,
    stable_hash,
)
from ..policy import CollectionBlocked, evaluate_scrape_url, validate_source_config


class _JsonLdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._inside = False
        self._buffer: list[str] = []
        self.blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "script":
            return
        attributes = {key.lower(): value for key, value in attrs}
        if (attributes.get("type") or "").lower() == "application/ld+json":
            self._inside = True
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._inside:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._inside:
            self.blocks.append("".join(self._buffer))
            self._inside = False


def _walk_jsonld(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        graph = value.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                yield from _walk_jsonld(item)
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from _walk_jsonld(item)


def _type_names(value: Any) -> set[str]:
    if isinstance(value, str):
        return {value.casefold()}
    if isinstance(value, list):
        return {str(item).casefold() for item in value}
    return set()


LISTING_TYPES = {
    "realestatelisting",
    "residence",
    "house",
    "apartment",
    "singlefamilyresidence",
    "product",
}


def _number(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("value") or value.get("price")
    try:
        return float(str(value).replace("$", "").replace(",", ""))
    except (TypeError, ValueError):
        return None


class JsonLdListingSource:
    """Collect Schema.org listing metadata from an explicitly approved source."""

    def __init__(
        self,
        source: dict[str, Any],
        *,
        user_agent: str,
        fetch_text: Callable[[str], str],
        fetch_robots: Callable[[str], str],
    ) -> None:
        validate_source_config(source)
        if source.get("kind") != "public_html_jsonld":
            raise CollectionBlocked("Source kind must be public_html_jsonld")
        if not source.get("terms_approved", False):
            raise CollectionBlocked("Source registry must explicitly approve automated reuse")
        self.source = source
        self.user_agent = user_agent
        self.fetch_text = fetch_text
        self.fetch_robots = fetch_robots

    def collect_page(self, url: str) -> list[PropertyRecord]:
        robots = self.fetch_robots(url)
        decision = evaluate_scrape_url(
            url,
            self.user_agent,
            terms_approved=True,
            robots_text=robots,
        )
        if not decision.allowed:
            raise CollectionBlocked(decision.reason)

        html = self.fetch_text(url)
        parser = _JsonLdParser()
        parser.feed(html)
        records: list[PropertyRecord] = []
        for block in parser.blocks:
            try:
                payload = json.loads(block)
            except json.JSONDecodeError:
                continue
            for item in _walk_jsonld(payload):
                if not (_type_names(item.get("@type")) & LISTING_TYPES):
                    continue
                record = self._to_record(item, url)
                if record:
                    records.append(record)
        return records

    def _to_record(self, item: dict[str, Any], page_url: str) -> PropertyRecord | None:
        offer = item.get("offers") if isinstance(item.get("offers"), dict) else {}
        address = item.get("address") if isinstance(item.get("address"), dict) else {}
        geo = item.get("geo") if isinstance(item.get("geo"), dict) else {}
        item_url = urljoin(page_url, item.get("url") or offer.get("url") or page_url)
        source_record_id = str(item.get("@id") or item.get("sku") or stable_hash(item)[:20])
        latitude = _number(geo.get("latitude"))
        longitude = _number(geo.get("longitude"))
        canonical_id = canonical_property_id(
            parcel_id=None,
            source_id=self.source["id"],
            source_record_id=source_record_id,
            latitude=latitude,
            longitude=longitude,
        )
        street = address.get("streetAddress")
        locality = address.get("addressLocality")
        full_address = ", ".join(str(part) for part in (street, locality) if part)
        record = PropertyRecord(
            canonical_id=canonical_id,
            source_record_id=source_record_id,
            title=normalize_whitespace(item.get("name") or item.get("headline")),
            description=normalize_whitespace(item.get("description")),
            address=normalize_whitespace(full_address),
            municipality=normalize_municipality(locality),
            postal_code=normalize_whitespace(address.get("postalCode")),
            property_type=next(iter(_type_names(item.get("@type"))), None),
            listing_status=normalize_whitespace(offer.get("availability")),
            price=_number(offer.get("price") or item.get("price")),
            bedrooms=_number(item.get("numberOfBedrooms") or item.get("numberOfRooms")),
            bathrooms=_number(item.get("numberOfBathroomsTotal")),
            latitude=latitude,
            longitude=longitude,
            attributes={"jsonld": item},
            provenance=Provenance(
                source_id=self.source["id"],
                source_url=item_url,
                license=self.source.get("license", ""),
                attribution=self.source.get("attribution", ""),
                raw_hash=stable_hash(item),
            ),
        )
        return record if record.searchable_text() else None

