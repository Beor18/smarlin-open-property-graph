from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from smarlin_open_graph.dataset import build_weak_supervision_pairs, write_jsonl_dataset
from smarlin_open_graph.models import PropertyRecord, Provenance
from smarlin_open_graph.storage import PropertyStore


def property_record(identifier: str, municipality: str, property_type: str) -> PropertyRecord:
    return PropertyRecord(
        canonical_id=identifier,
        source_record_id=identifier,
        municipality=municipality,
        property_type=property_type,
        title=f"{property_type} en {municipality}",
        description="Propiedad de prueba",
        provenance=Provenance(
            source_id="test",
            source_url=f"https://example.test/{identifier}",
            license="test",
            attribution="test",
            raw_hash=identifier,
        ),
    )


class StorageDatasetTests(unittest.TestCase):
    def test_store_and_build_dataset(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "test.sqlite3"
            with PropertyStore(db_path) as store:
                written = store.upsert_properties(
                    [
                        property_record("pr:1", "Cabo Rojo", "casa"),
                        property_record("pr:2", "San Juan", "apartamento"),
                    ]
                )
                self.assertEqual(written, 2)
                rows = list(store.iter_properties())
                pairs = build_weak_supervision_pairs(rows, seed=1)

            self.assertEqual(len(pairs), 4)
            output = Path(directory) / "dataset"
            counts = write_jsonl_dataset(pairs, output)
            self.assertEqual(sum(counts.values()), 4)
            first = json.loads((output / "train.jsonl").read_text().splitlines()[0])
            self.assertIn("query", first)
            self.assertIn("property_text", first)


if __name__ == "__main__":
    unittest.main()

