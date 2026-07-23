# /// script
# requires-python = ">=3.11"
# dependencies = ["huggingface-hub>=0.28"]
# ///
from __future__ import annotations

import argparse
import os
from pathlib import Path

from huggingface_hub import HfApi


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=Path("data/training"))
    parser.add_argument(
        "--repo-id",
        default=os.getenv("HF_DATASET_REPO", "Beor/smarlin-pr-open-property-dataset"),
    )
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()

    if not os.getenv("HF_TOKEN"):
        raise SystemExit("HF_TOKEN is required")
    required = [args.folder / "train.jsonl", args.folder / "validation.jsonl"]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise SystemExit(f"Missing dataset files: {', '.join(missing)}")

    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(
        repo_id=args.repo_id,
        repo_type="dataset",
        private=not args.public,
        exist_ok=True,
    )
    api.upload_folder(
        repo_id=args.repo_id,
        repo_type="dataset",
        folder_path=args.folder,
        path_in_repo="data",
        commit_message="Update Smarlin PR ranking dataset",
    )
    print(f"Uploaded dataset to https://huggingface.co/datasets/{args.repo_id}")


if __name__ == "__main__":
    main()

