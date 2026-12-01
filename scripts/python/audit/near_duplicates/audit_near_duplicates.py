# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : audit_near_duplicates.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Tuesday December 01 2026
#
# ===========================================================================

from __future__ import annotations

import argparse
import hashlib
import heapq
import json
import math
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterator, TextIO


ROOT = Path(__file__).resolve().parents[4]
DEFAULT_INPUT = ROOT / "data/interim/wikitext-103-raw/train.jsonl"
DEFAULT_OUTPUT = ROOT / "results/audit/near_duplicate_audit.json"
DEFAULT_THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7)
SHINGLE_SIZE = 5
SKETCH_SIZE = 256
SHINGLE_FINGERPRINT_BYTES = 16


@dataclass
class AuditState:
    stats: dict[str, int]
    documents: list[dict[str, str]]
    offsets: list[int]
    sizes: list[int]
    sketch_index: dict[bytes, int | list[int]]
    pair_counts: dict[str, int]
    candidates_after_length_filter: int = 0
    verified_candidates: int = 0
    maximum_similarity: float = 0.0
    maximum_pair: dict | None = None


def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Find near-duplicate article pairs using word-shingle Jaccard similarity.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--thresholds", type=float, nargs="+", default=DEFAULT_THRESHOLDS)
    return parser.parse_args()


def shingleFingerprints(tokens: list[str]) -> set[bytes]:
    fingerprints = set()
    last_start = len(tokens) - SHINGLE_SIZE
    for start in range(last_start + 1):
        shingle = "\x1f".join(tokens[start:start + SHINGLE_SIZE]).encode("utf-8")
        fingerprints.add(hashlib.blake2b(shingle, digest_size=SHINGLE_FINGERPRINT_BYTES).digest())
    return fingerprints


def uniqueArticles(path: Path, stats: dict[str, int]) -> Iterator[tuple[dict[str, str], set[bytes]]]:
    exact_hashes = set()
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            stats["articles_read"] += 1
            try:
                article = json.loads(line)
            except json.JSONDecodeError as error:
                raise SystemExit(f"Invalid JSON at {path}:{line_number}: {error}") from error
            if not isinstance(article, dict) or not isinstance(article.get("text"), str):
                raise SystemExit(f"Expected an article object with string 'text' at {path}:{line_number}")
            normalized = " ".join(article["text"].split())
            if not normalized:
                stats["empty_articles_skipped"] += 1
                continue
            exact_hash = hashlib.sha256(normalized.encode("utf-8")).digest()
            if exact_hash in exact_hashes:
                stats["exact_duplicates_skipped"] += 1
                continue
            exact_hashes.add(exact_hash)
            tokens = normalized.casefold().split()
            if len(tokens) < SHINGLE_SIZE:
                stats["short_articles_skipped"] += 1
                continue
            metadata = {"id": str(article.get("id", line_number)), "title": str(article.get("title") or "")}
            yield metadata, shingleFingerprints(tokens)


def bottomKSketch(shingles: set[bytes]) -> list[bytes]:
    return heapq.nsmallest(SKETCH_SIZE, shingles)


def candidateIndexes(sample: list[bytes], sketch_index: dict[bytes, int | list[int]]) -> set[int]:
    candidates = set()
    for fingerprint in sample:
        previous = sketch_index.get(fingerprint)
        if isinstance(previous, int):
            candidates.add(previous)
        elif previous:
            candidates.update(previous)
    return candidates


def indexSketch(sample: list[bytes], sketch_index: dict[bytes, int | list[int]], document_index: int) -> None:
    for fingerprint in sample:
        previous = sketch_index.get(fingerprint)
        if previous is None:
            sketch_index[fingerprint] = document_index
        elif isinstance(previous, int):
            sketch_index[fingerprint] = [previous, document_index]
        else:
            previous.append(document_index)


def readShingles(spool: BinaryIO, offset: int, shingle_count: int) -> set[bytes]:
    spool.seek(offset)
    raw_shingles = spool.read(shingle_count * SHINGLE_FINGERPRINT_BYTES)
    expected_bytes = shingle_count * SHINGLE_FINGERPRINT_BYTES
    if len(raw_shingles) != expected_bytes:
        raise OSError("Temporary shingle data ended unexpectedly")
    return {raw_shingles[index:index + SHINGLE_FINGERPRINT_BYTES] for index in range(0, expected_bytes, SHINGLE_FINGERPRINT_BYTES)}


def verifyCandidates(candidate_indexes: set[int], shingles: set[bytes], metadata: dict[str, str], documents: list[dict[str, str]], offsets: list[int], sizes: list[int], spool: BinaryIO, thresholds: list[float], pair_counts: dict[str, int], pairs_file: TextIO, maximum_similarity: float, maximum_pair: dict | None) -> tuple[int, int, float, dict | None]:
    candidates_after_length_filter = 0
    verified_candidates = 0
    current_size = len(shingles)
    for previous_index in sorted(candidate_indexes):
        previous_size = sizes[previous_index]
        if min(previous_size, current_size) / max(previous_size, current_size) < thresholds[0]:
            continue
        candidates_after_length_filter += 1
        previous_shingles = readShingles(spool, offsets[previous_index], previous_size)
        intersection_size = len(shingles & previous_shingles)
        union_size = previous_size + current_size - intersection_size
        similarity = intersection_size / union_size
        verified_candidates += 1
        if similarity > maximum_similarity:
            maximum_similarity = similarity
            maximum_pair = {"left": documents[previous_index], "right": metadata, "jaccard": similarity}
        for threshold in thresholds:
            if similarity >= threshold:
                pair_counts[str(threshold)] += 1
        if similarity >= thresholds[0]:
            pair_record = {
                "left": documents[previous_index],
                "right": metadata,
                "jaccard": similarity,
                "shared_shingles": intersection_size,
                "union_shingles": union_size,
            }
            pairs_file.write(json.dumps(pair_record, ensure_ascii=False) + "\n")
    return candidates_after_length_filter, verified_candidates, maximum_similarity, maximum_pair


def createAuditState(thresholds: list[float]) -> AuditState:
    stats = {"articles_read": 0, "empty_articles_skipped": 0, "exact_duplicates_skipped": 0, "short_articles_skipped": 0}
    return AuditState(stats, [], [], [], {}, {str(threshold): 0 for threshold in thresholds})


def processArticle(metadata: dict[str, str], shingles: set[bytes], state: AuditState, spool: BinaryIO, thresholds: list[float], pairs_file: TextIO) -> None:
    document_index = len(state.documents)
    spool.seek(0, 2)
    current_offset = spool.tell()
    current_size = len(shingles)
    spool.write(b"".join(sorted(shingles)))
    state.documents.append(metadata)
    state.offsets.append(current_offset)
    state.sizes.append(current_size)
    sample = bottomKSketch(shingles)
    candidates = candidateIndexes(sample, state.sketch_index)
    after_filter, verified, state.maximum_similarity, state.maximum_pair = verifyCandidates(
        candidates, shingles, metadata, state.documents, state.offsets, state.sizes, spool, thresholds,
        state.pair_counts, pairs_file, state.maximum_similarity, state.maximum_pair,
    )
    state.candidates_after_length_filter += after_filter
    state.verified_candidates += verified
    indexSketch(sample, state.sketch_index, document_index)


def scanArticles(input_path: Path, pairs_path: Path, output_dir: Path, thresholds: list[float]) -> AuditState:
    state = createAuditState(thresholds)
    with tempfile.TemporaryFile(prefix=".near_duplicates_", dir=output_dir) as spool, pairs_path.open("w", encoding="utf-8") as pairs_file:
        for metadata, shingles in uniqueArticles(input_path, state.stats):
            processArticle(metadata, shingles, state, spool, thresholds, pairs_file)
    return state


def auditCorpus(input_path: Path, output_path: Path, thresholds: list[float]) -> dict:
    start_time = time.perf_counter()
    pairs_path = output_path.with_name(f"{output_path.stem}_pairs.jsonl")
    if not input_path.is_file():
        raise SystemExit(f"Input JSONL file does not exist: {input_path}")
    if input_path.resolve() in {output_path.resolve(), pairs_path.resolve()}:
        raise SystemExit("Output paths must not overwrite the input JSONL file")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    state = scanArticles(input_path, pairs_path, output_path.parent, thresholds)
    possible_pairs = len(state.documents) * (len(state.documents) - 1) // 2
    return {
        "input": str(input_path),
        "articles_read": state.stats["articles_read"],
        "documents_indexed": len(state.documents),
        "empty_articles_skipped": state.stats["empty_articles_skipped"],
        "exact_duplicates_skipped": state.stats["exact_duplicates_skipped"],
        "short_articles_skipped": state.stats["short_articles_skipped"],
        "shingle_size_words": SHINGLE_SIZE,
        "shingle_fingerprint_bits": SHINGLE_FINGERPRINT_BYTES * 8,
        "candidate_generation": "bottom_k_shingle_sketch",
        "candidate_generation_is_approximate": True,
        "sketch_size": SKETCH_SIZE,
        "similarity": "exact_jaccard_over_unique_hashed_shingles",
        "thresholds": thresholds,
        "possible_document_pairs": possible_pairs,
        "candidate_pairs_after_length_filter": state.candidates_after_length_filter,
        "candidate_pairs_verified": state.verified_candidates,
        "verified_candidate_pairs_by_threshold": state.pair_counts,
        "maximum_candidate_jaccard": state.maximum_similarity,
        "maximum_pair": state.maximum_pair,
        "matching_pairs_file": str(pairs_path),
        "total_seconds": round(time.perf_counter() - start_time, 3),
    }


def main() -> None:
    args = parseArgs()
    thresholds = sorted(set(args.thresholds))
    if not thresholds or any(not math.isfinite(threshold) or threshold <= 0 or threshold > 1 for threshold in thresholds):
        raise SystemExit("Thresholds must be finite, greater than 0, and at most 1")
    output_data = auditCorpus(args.input, args.output, thresholds)
    args.output.write_text(json.dumps(output_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Articles read: {output_data['articles_read']}")
    print(f"Documents indexed: {output_data['documents_indexed']}")
    print(f"Exact duplicates skipped: {output_data['exact_duplicates_skipped']}")
    print(f"Verified candidate pairs by threshold: {output_data['verified_candidate_pairs_by_threshold']}")
    print(f"Maximum candidate Jaccard: {output_data['maximum_candidate_jaccard']:.6f}")
    print(f"Elapsed time: {output_data['total_seconds']:.2f} s")
    print(f"Results saved to {args.output}")
    print(f"Matching pairs: {output_data['matching_pairs_file']}")


if __name__ == "__main__":
    main()
