# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : audit_dataset.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Monday November 30 2026
#
# ===========================================================================
from __future__ import annotations
import argparse
import hashlib
import json
import re
from itertools import combinations
from pathlib import Path
from typing import Iterator
import pyarrow.parquet as pq


REVISION = "b08601e04326c79dfdd32d625aee71d232d685c3"
SPLITS = ("train", "validation", "test")
BATCH_SIZE = 8192
HEADING_PATTERN = re.compile(r"^(=+(?:\s+=+)*)\s+.+?\s+\1$")
DEFAULT_DATASET_DIR = Path("data/wikitext-103-raw/wikitext-103-raw-v1")
DEFAULT_OUTPUT = Path("results/audit/dataset_audit.json")


def textValues(files: list[Path]) -> Iterator[str]:
    for file in files:
        parquet = pq.ParquetFile(file)
        if "text" not in parquet.schema_arrow.names:
            raise SystemExit(f"Missing 'text' column in {file}")

        for batch in parquet.iter_batches(batch_size=BATCH_SIZE, columns=["text"]):
            for value in batch.column(0).to_pylist():
                yield value or ""


def digest(text: str) -> bytes:
    return hashlib.sha256(text.encode("utf-8")).digest()


def auditSplit(files: list[Path]) -> tuple[dict, set[bytes]]:
    unique_hashes = set()
    repeated_hashes = set()
    rows = 0
    empty_rows = 0
    text_bytes = 0
    word_count = 0
    repeated_groups = 0
    repeated_rows = 0
    single_equals_candidates = 0
    multi_equals_candidates = 0

    for text in textValues(files):
        rows += 1
        stripped = text.strip()

        if not stripped:
            empty_rows += 1
            continue

        text_bytes += len(text.encode("utf-8"))
        word_count += len(text.split())
        text_hash = digest(text)
        if text_hash in unique_hashes:
            repeated_rows += 1
            if text_hash not in repeated_hashes:
                repeated_groups += 1
                repeated_hashes.add(text_hash)
        else:
            unique_hashes.add(text_hash)

        heading = HEADING_PATTERN.match(stripped)
        if heading:
            if heading.group(1).count("=") > 1:
                multi_equals_candidates += 1
            else:
                single_equals_candidates += 1

    summary = {
        "files": [str(file) for file in files],
        "rows": rows,
        "empty_rows": empty_rows,
        "nonempty_rows": rows - empty_rows,
        "nonempty_text_bytes": text_bytes,
        "whitespace_tokens": word_count,
        "unique_nonempty_text_values": len(unique_hashes),
        "exact_duplicate_groups": repeated_groups,
        "exact_duplicate_rows": repeated_rows,
        "single_equals_heading_candidates": single_equals_candidates,
        "multi_equals_heading_candidates": multi_equals_candidates,
    }

    return summary, unique_hashes


def overlapExamples(files: list[Path], shared: set[bytes]) -> list[str]:
    examples = []

    for text in textValues(files):
        if text.strip() and digest(text) in shared:
            examples.append(text.strip())
        if len(examples) == 5:
            break
    return examples


def auditOverlaps(files_by_split: dict[str, list[Path]], hashes_by_split: dict[str, set[bytes]]) -> dict:
    overlaps = {}

    for left, right in combinations(SPLITS, 2):
        shared = hashes_by_split[left] & hashes_by_split[right]
        key = f"{left}__{right}"
        overlaps[key] = {"shared_unique_nonempty_rows": len(shared), "examples": overlapExamples(files_by_split[right], shared)}
    return overlaps


def main() -> None:
    summaries = {}
    hashes_by_split = {}

    parser = argparse.ArgumentParser(description="Audit WikiText-103 Parquet files without modifying them.")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    files_by_split = {split: sorted(args.dataset_dir.glob(f"{split}-*.parquet")) for split in SPLITS}
    missing = [split for split, files in files_by_split.items() if not files]
    if missing:
        raise SystemExit(f"No Parquet files found for {', '.join(missing)} in {args.dataset_dir}")
    for split in SPLITS:
        summaries[split], hashes_by_split[split] = auditSplit(files_by_split[split])
    output_data = {
        "dataset": "Salesforce/wikitext",
        "configuration": "wikitext-103-raw-v1",
        "revision": REVISION,
        "splits": summaries,
        "cross_split_exact_row_overlaps": auditOverlaps(files_by_split, hashes_by_split),
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    output_json = json.dumps(output_data, indent=2, ensure_ascii=False) + "\n"
    args.output.write_text(output_json, encoding="utf-8")
    for split, summary in summaries.items():
        print(f"{split}: rows={summary['rows']}, empty={summary['empty_rows']}, exact duplicate rows={summary['exact_duplicate_rows']}")
    for pair, overlap in output_data["cross_split_exact_row_overlaps"].items():
        print(f"{pair}: {overlap['shared_unique_nonempty_rows']} shared exact rows")
    print(f"Results saved to {args.output}")


if __name__ == "__main__":
    main()
