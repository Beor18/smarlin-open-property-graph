from __future__ import annotations

import json
import random
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .models import TrainingPair


QUERY_TEMPLATES = (
    "Busco {property_type} en {municipality}{budget}",
    "Quiero vivir en {municipality} y necesito {property_type}{budget}",
    "Looking for a {property_type} in {municipality}{budget}",
    "Busco una propiedad para vivir cerca de {municipality}{budget}",
)


def _property_type(row: dict[str, Any]) -> str:
    return (row.get("property_type") or "propiedad").lower()


def _query_for(row: dict[str, Any], template_index: int) -> str:
    municipality = row.get("municipality") or "Puerto Rico"
    price = row.get("price")
    budget = f" por menos de ${price * 1.1:,.0f}" if price else ""
    template = QUERY_TEMPLATES[template_index % len(QUERY_TEMPLATES)]
    return template.format(
        property_type=_property_type(row),
        municipality=municipality,
        budget=budget,
    )


def split_for_id(property_id: str) -> str:
    bucket = sum(property_id.encode("utf-8")) % 10
    return "validation" if bucket == 0 else "train"


def build_weak_supervision_pairs(
    rows: Iterable[dict[str, Any]],
    *,
    seed: int = 42,
    max_pairs: int | None = None,
) -> list[TrainingPair]:
    """Create an auditable bootstrap dataset.

    These labels are weak supervision, not ground truth. Production quality
    requires broker review and behavioral feedback.
    """

    properties = list(rows)
    if len(properties) < 2:
        return []
    rng = random.Random(seed)
    pairs: list[TrainingPair] = []
    for index, positive in enumerate(properties):
        query = _query_for(positive, index)
        split = split_for_id(positive["canonical_id"])
        pairs.append(
            TrainingPair(
                query=query,
                property_id=positive["canonical_id"],
                property_text=positive["searchable_text"],
                label=1.0,
                split=split,
                generation_method="weak_supervision_template_v1",
            )
        )
        negatives = [
            candidate
            for candidate in properties
            if candidate["canonical_id"] != positive["canonical_id"]
            and (
                candidate.get("municipality") != positive.get("municipality")
                or candidate.get("property_type") != positive.get("property_type")
            )
        ]
        negative = rng.choice(negatives or [p for p in properties if p is not positive])
        pairs.append(
            TrainingPair(
                query=query,
                property_id=negative["canonical_id"],
                property_text=negative["searchable_text"],
                label=0.0,
                split=split,
                generation_method="weak_supervision_template_v1",
            )
        )
        if max_pairs is not None and len(pairs) >= max_pairs:
            return pairs[:max_pairs]
    return pairs


def write_jsonl_dataset(pairs: Iterable[TrainingPair], output_dir: str | Path) -> dict[str, int]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    handles = {
        "train": (output / "train.jsonl").open("w", encoding="utf-8"),
        "validation": (output / "validation.jsonl").open("w", encoding="utf-8"),
    }
    counts = {"train": 0, "validation": 0}
    try:
        for pair in pairs:
            split = pair.split if pair.split in handles else "train"
            handles[split].write(json.dumps(pair.to_dict(), ensure_ascii=False) + "\n")
            counts[split] += 1
    finally:
        for handle in handles.values():
            handle.close()

    card = {
        "dataset_name": "Smarlin Puerto Rico Open Property Relevance",
        "task": "text-ranking",
        "labels": {"0.0": "not_relevant", "1.0": "relevant"},
        "splits": counts,
        "warning": (
            "Bootstrap labels use weak supervision. Review samples with a licensed "
            "Puerto Rico broker before production training."
        ),
    }
    (output / "dataset_card.json").write_text(
        json.dumps(card, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return counts

