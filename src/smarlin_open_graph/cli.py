from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .config import find_source, load_sources
from .dataset import build_weak_supervision_pairs, write_jsonl_dataset
from .http import JsonHttpClient
from .sources import ArcGISParcelSource, CensusMunicipalitySource
from .storage import PropertyStore


def _client() -> JsonHttpClient:
    return JsonHttpClient(
        user_agent=os.getenv(
            "SOPG_USER_AGENT",
            "SmarlinOpenPropertyGraph/0.1 (+https://smarlin.kelvingarciapr.com)",
        ),
        timeout_seconds=float(os.getenv("SOPG_REQUEST_TIMEOUT_SECONDS", "45")),
        request_delay_seconds=float(os.getenv("SOPG_REQUEST_DELAY_SECONDS", "1")),
    )


def _database(args: argparse.Namespace) -> Path:
    return Path(args.database or os.getenv("SOPG_DATABASE_PATH", "data/smarlin_pr.sqlite3"))


def command_init(args: argparse.Namespace) -> int:
    with PropertyStore(_database(args)) as store:
        print(json.dumps({"database": str(store.path), "properties": store.count_properties()}))
    return 0


def command_ingest_crim(args: argparse.Namespace) -> int:
    config = load_sources(args.sources)
    source = find_source(config, "crim_parcelas_2018")
    collector = ArcGISParcelSource(source, _client().get_json)
    with PropertyStore(_database(args)) as store:
        written = store.upsert_properties(
            collector.iter_records(page_size=args.page_size, max_records=args.limit)
        )
        print(json.dumps({"source": source["id"], "written": written}))
    return 0


def command_ingest_census(args: argparse.Namespace) -> int:
    config = load_sources(args.sources)
    source = find_source(config, "census_acs5_2024_pr")
    collector = CensusMunicipalitySource(source, _client().get_json)
    with PropertyStore(_database(args)) as store:
        written = store.upsert_municipality_profiles(collector.iter_profiles())
        print(json.dumps({"source": source["id"], "written": written}))
    return 0


def command_build_dataset(args: argparse.Namespace) -> int:
    with PropertyStore(_database(args)) as store:
        pairs = build_weak_supervision_pairs(
            store.iter_properties(),
            seed=args.seed,
            max_pairs=args.max_pairs,
        )
    counts = write_jsonl_dataset(pairs, args.output)
    print(json.dumps({"output": args.output, "counts": counts}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smarlin-graph",
        description="Public-data property graph for Puerto Rico.",
    )
    parser.add_argument("--database", help="SQLite database path")
    parser.add_argument("--sources", default="config/sources.json", help="Source registry JSON")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init-db", help="Create/inspect the local index")
    init.set_defaults(handler=command_init)

    crim = subparsers.add_parser("ingest-crim", help="Collect CRIM parcel features")
    crim.add_argument("--page-size", type=int, default=500)
    crim.add_argument("--limit", type=int)
    crim.set_defaults(handler=command_ingest_crim)

    census = subparsers.add_parser("ingest-census", help="Collect municipality housing context")
    census.set_defaults(handler=command_ingest_census)

    dataset = subparsers.add_parser("build-dataset", help="Build weak-supervision ranking pairs")
    dataset.add_argument("--output", default="data/training")
    dataset.add_argument("--seed", type=int, default=42)
    dataset.add_argument("--max-pairs", type=int)
    dataset.set_defaults(handler=command_build_dataset)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())

