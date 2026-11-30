# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : download_dataset.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Monday November 30 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
from pathlib import Path

try:
    from huggingface_hub import HfApi, snapshot_download
except ModuleNotFoundError as error:
    if error.name != "huggingface_hub":
        raise
    raise SystemExit("Missing dependency 'huggingface_hub'; install with: python3 -m pip install -r requirement.txt") from error


REPO = "Salesforce/wikitext"
REVISION = "b08601e04326c79dfdd32d625aee71d232d685c3"
RAW_SUBSET = "wikitext-103-raw-v1"
EXPECTED_FILES = (
    f"{RAW_SUBSET}/train-00000-of-00002.parquet",
    f"{RAW_SUBSET}/train-00001-of-00002.parquet",
    f"{RAW_SUBSET}/validation-00000-of-00001.parquet",
    f"{RAW_SUBSET}/test-00000-of-00001.parquet",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination",
        nargs="?",
        type=Path,
        default=Path("data/wikitext-103-raw"),
        help="folder for downloaded files (default: data/wikitext-103-raw)",
    )
    args = parser.parse_args()
    if all((args.destination / file).is_file() for file in EXPECTED_FILES):
        print(f"All {RAW_SUBSET} Parquet files already exist in {args.destination}; skipping download.")
        return
    files = HfApi().list_repo_files(repo_id=REPO, repo_type="dataset", revision=REVISION)
    parquet_files = [path for path in files if path.endswith(".parquet")]
    selected: list[str] = []
    for subset in (RAW_SUBSET, "wikitext-103-v1"):
        selected = [path for path in parquet_files if path.startswith(subset + "/")]
        if selected:
            break
    if not selected:
        raise SystemExit(f"No WikiText-103 Parquet files found in {REPO}@{REVISION}. " "Check that the revision is accessible and contains the expected subset.")
    print(f"Downloading {len(selected)} Parquet file(s) from {REPO}@{REVISION}:")
    for path in selected:
        print(f"  {path}")
    snapshot_download(repo_id=REPO, repo_type="dataset", revision=REVISION, allow_patterns=selected, local_dir=str(args.destination))
    print(f"\nDataset saved to: {args.destination}")


if __name__ == "__main__":
    main()
