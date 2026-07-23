# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED = {
    "query": str,
    "property_id": str,
    "property_text": str,
    "label": (int, float),
    "split": str,
    "generation_method": str,
}


def validate_file(path: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    rows = 0
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            rows += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"{path}:{line_number}: invalid JSON: {exc}")
                continue
            for key, expected in REQUIRED.items():
                if key not in row:
                    errors.append(f"{path}:{line_number}: missing {key}")
                elif not isinstance(row[key], expected):
                    errors.append(f"{path}:{line_number}: invalid type for {key}")
            if isinstance(row.get("label"), (int, float)) and not 0 <= row["label"] <= 1:
                errors.append(f"{path}:{line_number}: label outside [0,1]")
    if not rows:
        errors.append(f"{path}: no records")
    return rows, errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    total = 0
    errors: list[str] = []
    for path in args.files:
        rows, file_errors = validate_file(path)
        total += rows
        errors.extend(file_errors)
    print(json.dumps({"rows": total, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

