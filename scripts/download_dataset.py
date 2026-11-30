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
# Project     : project_proposal
# Author      : Nicolas Dumetz
#
# Created     : Monday November 30 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path
from huggingface_hub import HfApi, snapshot_download


REPO = "Salesforce/wikitext"
REVISION = "b08601e04326c79dfdd32d625aee71d232d685c3"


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
    if importlib.util.find_spec("huggingface_hub") is None:
        print("Installing Python dependency: huggingface_hub")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "huggingface_hub"])
    files = HfApi().list_repo_files(repo_id=REPO, repo_type="dataset", revision=REVISION)
    parquet_files = [path for path in files if path.endswith(".parquet")]
    selected: list[str] = []
    for subset in ("wikitext-103-raw-v1", "wikitext-103-v1"):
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
