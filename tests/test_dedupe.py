from __future__ import annotations

import unittest

from smarlin_open_graph.dedupe import duplicate_score


class DedupeTests(unittest.TestCase):
    def test_same_parcel_is_exact_duplicate(self) -> None:
        self.assertEqual(duplicate_score({"parcel_id": "A"}, {"parcel_id": "A"}), 1.0)

    def test_different_records_score_lower(self) -> None:
        score = duplicate_score(
            {
                "parcel_id": None,
                "address": "1 Calle Sol",
                "description": "Casa azul",
                "latitude": 18.40,
                "longitude": -66.10,
                "price": 200000,
            },
            {
                "parcel_id": None,
                "address": "99 Avenida Mar",
                "description": "Terreno agrícola",
                "latitude": 18.20,
                "longitude": -67.10,
                "price": 50000,
            },
        )
        self.assertLess(score, 0.5)


if __name__ == "__main__":
    unittest.main()

