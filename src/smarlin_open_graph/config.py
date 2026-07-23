from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def load_sources(path: str | Path | None = None) -> dict[str, Any]:
    resolved = Path(path or os.getenv("SOPG_SOURCES_PATH", "config/sources.json"))
    return json.loads(resolved.read_text(encoding="utf-8"))


def find_source(config: dict[str, Any], source_id: str) -> dict[str, Any]:
    for source in config.get("sources", []):
        if source.get("id") == source_id:
            return source
    raise KeyError(f"Source not found: {source_id}")

