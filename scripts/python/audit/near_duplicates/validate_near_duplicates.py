# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : validate_near_duplicates.py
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
from pathlib import Path

from audit_near_duplicates import DEFAULT_INPUT, SHINGLE_SIZE, SHINGLE_FINGERPRINT_BYTES, SKETCH_SIZE, bottomKSketch, candidateIndexes, indexSketch, shingleFingerprints


DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[4] / "results/audit"
DEFAULT_SAMPLE_SIZE = 1000
DEFAULT_SEED = 42
DEFAULT_SYNTHETIC_BASE_COUNT = 20
KEEP_FRACTIONS = (0.9, 0.7, 0.5, 0.35)


def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Measure bottom-k candidate recall against exhaustive Jaccard on a fixed sample.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--sample-size", type=int, default=DEFAULT_SAMPLE_SIZE)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--synthetic-base-count", type=int, default=DEFAULT_SYNTHETIC_BASE_COUNT)
    parser.add_argument("--thresholds", type=float, nargs="+", default=(0.3, 0.4, 0.5, 0.6, 0.7))
    return parser.parse_args()


def sampleArticles(input_path: Path, sample_size: int, seed: int) -> tuple[list[dict[str, str]], dict[str, int]]:
    stats = {"articles_read": 0, "empty_articles_skipped": 0, "exact_duplicates_skipped": 0, "short_articles_skipped": 0, "eligible_articles": 0}
    exact_hashes = set()
    selected = []
    with input_path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            stats["articles_read"] += 1
            try:
                article = json.loads(line)
            except json.JSONDecodeError as error:
                raise SystemExit(f"Invalid JSON at {input_path}:{line_number}: {error}") from error
            if not isinstance(article, dict) or not isinstance(article.get("text"), str):
                raise SystemExit(f"Expected an article object with string 'text' at {input_path}:{line_number}")
            normalized = " ".join(article["text"].split())
            if not normalized:
                stats["empty_articles_skipped"] += 1
                continue
            exact_hash = hashlib.sha256(normalized.encode("utf-8")).digest()
            if exact_hash in exact_hashes:
                stats["exact_duplicates_skipped"] += 1
                continue
            exact_hashes.add(exact_hash)
            if len(normalized.casefold().split()) < SHINGLE_SIZE:
                stats["short_articles_skipped"] += 1
                continue
            stats["eligible_articles"] += 1
            article_id = str(article.get("id", line_number))
            rank = int.from_bytes(hashlib.sha256(f"{seed}\0{article_id}".encode("utf-8")).digest(), "big")
            entry = (-rank, -line_number, {"id": article_id, "title": str(article.get("title") or ""), "text": normalized})
            if len(selected) < sample_size:
                heapq.heappush(selected, entry)
            elif entry[:2] > selected[0][:2]:
                heapq.heapreplace(selected, entry)
    articles = [entry[2] for entry in sorted(selected, key=lambda item: (-item[0], -item[1]))]
    return articles, stats


def articleRecords(articles: list[dict[str, str]]) -> list[dict]:
    records = []
    for article in articles:
        shingles = shingleFingerprints(article["text"].casefold().split())
        records.append({"metadata": {"id": article["id"], "title": article["title"]}, "shingles": shingles})
    return records


def candidatePairs(records: list[dict], minimum_threshold: float) -> set[tuple[int, int]]:
    sketch_index = {}
    candidates = set()

    for document_index, record in enumerate(records):
        sample = bottomKSketch(record["shingles"])
        current_size = len(record["shingles"])

        for previous_index in candidateIndexes(sample, sketch_index):
            previous_size = len(records[previous_index]["shingles"])
            size_ratio = min(previous_size, current_size) / max(previous_size, current_size)

            if size_ratio >= minimum_threshold:
                candidates.add((previous_index, document_index))

        indexSketch(sample, sketch_index, document_index)

    return candidates

def jaccard(left: set[bytes], right: set[bytes]) -> float:
    intersection_size = len(left & right)
    return intersection_size / (len(left) + len(right) - intersection_size)


def pairMetrics(records: list[dict], thresholds: list[float], candidates: set[tuple[int, int]] | None = None) -> dict:
    exact_counts = {str(threshold): 0 for threshold in thresholds}
    candidates = candidatePairs(records, min(thresholds)) if candidates is None else candidates
    candidate_exact_counts = {str(threshold): 0 for threshold in thresholds}
    for left_index in range(len(records)):
        for right_index in range(left_index + 1, len(records)):
            similarity = jaccard(records[left_index]["shingles"], records[right_index]["shingles"])
            for threshold in thresholds:
                if similarity >= threshold:
                    exact_counts[str(threshold)] += 1
    for left_index, right_index in sorted(candidates):
        similarity = jaccard(records[left_index]["shingles"], records[right_index]["shingles"])
        for threshold in thresholds:
            if similarity >= threshold:
                candidate_exact_counts[str(threshold)] += 1
    metrics = {}
    for threshold in thresholds:
        key = str(threshold)
        exact_count = exact_counts[key]
        found_count = candidate_exact_counts[key]
        recall = found_count / exact_count if exact_count else None
        precision = found_count / len(candidates) if candidates else None
        metrics[key] = {
            "exact_pairs": exact_count,
            "candidate_pairs_proposed": len(candidates),
            "candidate_exact_pairs": found_count,
            "recall": recall,
            "recall_status": "measurable" if exact_count else "not_measurable",
            "candidate_precision": precision,
            "candidate_precision_status": "measurable" if candidates else "not_measurable",
        }
    return metrics


def naturalResults(input_path: Path, articles: list[dict[str, str]], stats: dict[str, int], thresholds: list[float], seed: int) -> dict:
    records = articleRecords(articles)
    return {
        "dataset": "natural_wikitext_sample",
        "input": str(input_path),
        "sample_seed": seed,
        "sample_selection": "lowest_sha256_rank_of_seed_and_article_id",
        "sample_size": len(articles),
        "input_article_counts": stats,
        "sampled_article_ids": [article["id"] for article in articles],
        "shingle_size_words": SHINGLE_SIZE,
        "shingle_fingerprint_bits": SHINGLE_FINGERPRINT_BYTES * 8,
        "candidate_generation": "bottom_k_shingle_sketch",
        "candidate_generation_is_approximate": True,
        "sketch_size": SKETCH_SIZE,
        "metrics_by_threshold": pairMetrics(records, thresholds),
    }


def syntheticRecords(articles: list[dict[str, str]], base_count: int) -> tuple[list[dict], list[str]]:
    bases = [article for article in articles if len(article["text"].casefold().split()) >= 100][:base_count]
    if not bases:
        raise SystemExit("The fixed sample contains no article long enough for controlled variants")
    records = []
    for article in bases:
        tokens = article["text"].casefold().split()
        base_id = f"synthetic-base-{article['id']}"
        records.append({"metadata": {"id": base_id, "title": article["title"], "source_id": article["id"], "kind": "base"}, "shingles": shingleFingerprints(tokens)})
        for fraction in KEEP_FRACTIONS:
            kept_tokens = max(SHINGLE_SIZE, int(len(tokens) * fraction))
            variant_id = f"synthetic-{article['id']}-keep-{int(fraction * 100)}"
            records.append({
                "metadata": {"id": variant_id, "title": article["title"], "source_id": article["id"], "kind": "variant", "keep_fraction": fraction},
                "shingles": shingleFingerprints(tokens[:kept_tokens]),
            })
    return records, [article["id"] for article in bases]


def controlledPairDetails(records: list[dict], candidates: set[tuple[int, int]]) -> list[dict]:
    base_indexes = {record["metadata"]["source_id"]: index for index, record in enumerate(records) if record["metadata"]["kind"] == "base"}
    details = []
    for index, record in enumerate(records):
        metadata = record["metadata"]
        if metadata["kind"] != "variant":
            continue
        base_index = base_indexes[metadata["source_id"]]
        pair_key = (min(index, base_index), max(index, base_index))
        details.append({
            "base_id": records[base_index]["metadata"]["id"],
            "variant_id": metadata["id"],
            "keep_fraction": metadata["keep_fraction"],
            "exact_jaccard": jaccard(records[base_index]["shingles"], record["shingles"]),
            "proposed_by_sketch": pair_key in candidates,
        })
    return details


def syntheticResults(articles: list[dict[str, str]], base_count: int, thresholds: list[float]) -> dict:
    records, base_ids = syntheticRecords(articles, base_count)
    candidates = candidatePairs(records, min(thresholds))
    return {
        "dataset": "controlled_prefix_truncation_variants",
        "base_article_ids": base_ids,
        "keep_fractions": list(KEEP_FRACTIONS),
        "synthetic_article_count": len(records),
        "controlled_base_variant_pairs": controlledPairDetails(records, candidates),
        "shingle_size_words": SHINGLE_SIZE,
        "shingle_fingerprint_bits": SHINGLE_FINGERPRINT_BYTES * 8,
        "candidate_generation": "bottom_k_shingle_sketch",
        "candidate_generation_is_approximate": True,
        "sketch_size": SKETCH_SIZE,
        "metrics_by_threshold": pairMetrics(records, thresholds, candidates),
    }


def main() -> None:
    args = parseArgs()
    thresholds = sorted(set(args.thresholds))
    if args.sample_size < 1 or args.synthetic_base_count < 1:
        raise SystemExit("Sample size and synthetic base count must be positive")
    if not thresholds or any(not math.isfinite(threshold) or not 0 < threshold <= 1 for threshold in thresholds):
        raise SystemExit("Thresholds must be finite, greater than 0, and at most 1")
    if not args.input.is_file():
        raise SystemExit(f"Input JSONL file does not exist: {args.input}")
    articles, stats = sampleArticles(args.input, args.sample_size, args.seed)
    if not articles:
        raise SystemExit("No eligible articles were found in the input JSONL")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    natural_path = args.output_dir / "near_duplicate_validation_natural.json"
    synthetic_path = args.output_dir / "near_duplicate_validation_synthetic.json"
    natural_data = naturalResults(args.input, articles, stats, thresholds, args.seed)
    synthetic_data = syntheticResults(articles, args.synthetic_base_count, thresholds)
    natural_path.write_text(json.dumps(natural_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    synthetic_path.write_text(json.dumps(synthetic_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Natural sample results: {natural_path}")
    print(f"Synthetic variant results: {synthetic_path}")


if __name__ == "__main__":
    main()
