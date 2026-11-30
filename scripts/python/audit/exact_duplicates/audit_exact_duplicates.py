# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : audit_exact_duplicates.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Tuesday December 01 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
import hashlib
import json
from collections import defaultdict
from itertools import combinations, product
from pathlib import Path


SPLITS = ("train", "validation", "test")
DEFAULT_INPUT_DIR = Path("data/interim/wikitext-103-raw")
DEFAULT_OUTPUT = Path("results/audit/exact_duplicate_audit.json")


def normalizedHash(text: str) -> str:
    normalized_text = " ".join(text.split())
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


def loadArticles(input_dir: Path) -> dict[str, dict[str, list[dict]]]:
    articles_by_split = {}
    for split in SPLITS:
        path = input_dir / f"{split}.jsonl"
        if not path.is_file():
            raise SystemExit(f"Missing JSONL file: {path}")
        articles_by_hash = defaultdict(list)
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                try:
                    article = json.loads(line)
                    article_id = article["id"]
                    title = article.get("title") or ""
                    text = article["text"]
                except (json.JSONDecodeError, KeyError, TypeError) as error:
                    raise SystemExit(f"Invalid article at {path}:{line_number}: {error}") from error
                articles_by_hash[normalizedHash(text)].append({"id": article_id, "title": title})
        articles_by_split[split] = dict(articles_by_hash)
    return articles_by_split


def withinSplitDuplicates(articles_by_hash: dict[str, list[dict]]) -> list[dict]:
    return [{"hash": text_hash, "articles": articles} for text_hash, articles in articles_by_hash.items() if len(articles) > 1]


def crossSplitOverlaps(articles_by_split: dict[str, dict[str, list[dict]]]) -> dict:
    overlaps = {}
    for left, right in combinations(SPLITS, 2):
        shared_hashes = articles_by_split[left].keys() & articles_by_split[right].keys()
        groups = []
        for text_hash in sorted(shared_hashes):
            pairs = [{"left": left_article, "right": right_article} for left_article, right_article in product(articles_by_split[left][text_hash], articles_by_split[right][text_hash])]
            groups.append({"hash": text_hash, "pairs": pairs})
        overlaps[f"{left}__{right}"] = {"shared_unique_texts": len(shared_hashes), "article_pair_count": sum(len(group["pairs"]) for group in groups), "groups": groups}
    return overlaps


def main() -> None:
    parser = argparse.ArgumentParser(description="Find exact duplicate articles in extracted WikiText JSONL files.")
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    articles_by_split = loadArticles(args.input_dir)
    train_duplicates = withinSplitDuplicates(articles_by_split["train"])
    cross_split = crossSplitOverlaps(articles_by_split)
    article_counts = {split: sum(len(group) for group in groups.values()) for split, groups in articles_by_split.items()}
    output_data = {
        "hash_algorithm": "sha256",
        "whitespace_normalization": "collapse_consecutive_whitespace",
        "article_counts": article_counts,
        "train_extraction_is_provisional": True,
        "provisional_train_article_count": article_counts["train"],
        "train_internal_exact_duplicates": {
            "duplicate_groups": len(train_duplicates),
            "duplicate_articles_beyond_first": sum(len(group["articles"]) - 1 for group in train_duplicates),
            "groups": train_duplicates,
        },
        "cross_split_exact_overlaps": cross_split,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Train articles: {output_data['article_counts']['train']} (provisional extraction)")
    print(f"Train duplicate groups: {len(train_duplicates)}")
    for pair, result in cross_split.items():
        print(f"{pair}: {result['shared_unique_texts']} shared texts, {result['article_pair_count']} article pairs")
    print(f"Results saved to {args.output}")


if __name__ == "__main__":
    main()
