# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : select_benchmark_sources.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Wednesday December 02 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
import hashlib
import json
import unicodedata
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
DEFAULT_INPUT = ROOT / "data/interim/wikitext-103-raw/train.jsonl"
BENCHMARK_DIR = ROOT / "data/processed/near_duplicate_benchmark"
SEED = 42
JACCARD_THRESHOLD = 0.70
CATEGORIES = (("300-600", 300, 600), ("601-1000", 601, 1000), ("1001-1500", 1001, 1500))
SOURCE_QUOTAS = {"development": 10, "test": 20}
DISTRACTOR_QUOTAS = {"development": 50, "test": 100}
ENSEMBLE_ORDER = ("pilot", "development", "test")
NORMALIZATION = "Unicode NFC, casefold, then split on whitespace; punctuation remains in tokens."
PILOT_RESERVATIONS = (
    ("train-017235", "fa711c90191c2a5eced17a85401d0a080890ed1346c0dbc81937d735dd7ff44d", "d5ef4167817dab4a889244c0c598838e142a5e51a91fa9b966028815851b9ce5"),
    ("train-017751", "bd63e79e00898af6a61b4db764fc71c76f1a2b8515df7a81d1a671a22c832015", "7d72a6f8df73670690bd05fcbdc68327de8500543e7848cf0efe4ed28a4232bb"),
    ("train-017465", "b41ec367267bf3f44abde3f164ae236d8e7eea8007ac4cd6e4e30ede06324405", "b9f77b7e3dc94f73defcd10875991232e27795d3074bfd2c8d416c2985b72574"),
    ("train-026349", "b71c7e4f7b7878bacc58abf8c734b865c464e6c48622bfc6327148be2877c458", "3b421cf8a58199d92506d0c949d85e2bc44f39a60aebe959103b460ca7966607"),
    ("train-022704", "334b8cd0b0c5e262710d164943b7cc4c984c60303a6c8d106b96c94356d40e38", "195b781353331221aac98758fdf658fd128f42aa3c485d88c23dd1a73f636214"),
    ("train-025878", "9df3b87bf079c0a80cee168b0122883ba914f3cc57fedf5b9352b1ff0d449f71", "3027f7d8a1b719810e24ca01705f525db4e11279c6f83b2ca76d5c815af7f1f3"),
)


def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Select source and distractor articles for the near-duplicate benchmark.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--benchmark-dir", type=Path, default=BENCHMARK_DIR)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--overwrite", action="store_true", help="Replace existing development and test output files.")
    return parser.parse_args()


def normalizeText(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def categoryForCount(token_count: int) -> tuple[str, int, int] | None:
    return next((category for category in CATEGORIES if category[1] <= token_count <= category[2]), None)


def articleRank(seed: int, article_id: str) -> bytes:
    return hashlib.sha256(f"{seed}\0{article_id}".encode("utf-8")).digest()


def articleFingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fileFingerprint(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def manifestPath(path: Path) -> str:
    return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)


def reservedPilotRecords(input_path: Path, reservations: dict[str, tuple[str, str]]) -> dict[str, dict]:
    records = {}
    with input_path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and isinstance(record.get("id"), str) and record["id"] in reservations:
                if record["id"] in records:
                    raise SystemExit(f"Duplicate reserved pilot article ID in train JSONL: {record['id']}")
                records[record["id"]] = record
    missing_ids = set(reservations) - set(records)
    if missing_ids:
        raise SystemExit(f"Reserved pilot articles are missing from train JSONL: {', '.join(sorted(missing_ids))}")
    return records


def makePilotArticle(article_id: str, fingerprints: tuple[str, str], record: dict, seed: int) -> dict:
    source_hash, expected_normalized_hash = fingerprints
    text = record.get("text")
    if not isinstance(text, str) or not normalizeText(text) or articleFingerprint(text) != source_hash:
        raise SystemExit(f"Reserved pilot article has missing text or a source fingerprint mismatch: {article_id}")
    normalized = normalizeText(text)
    normalized_hash = articleFingerprint(normalized)
    if normalized_hash != expected_normalized_hash:
        raise SystemExit(f"Reserved pilot article has a normalized fingerprint mismatch: {article_id}")
    token_count = len(normalized.split())
    category = categoryForCount(token_count)
    if category is None:
        raise SystemExit(f"Pilot article is outside the required length bands: {article_id} ({token_count} tokens)")
    return {"id": article_id, "title": str(record.get("title") or ""), "text": text, "normalized_text": normalized, "token_count": token_count, "length_category": category[0], "source_text_sha256": source_hash, "normalized_text_sha256": normalized_hash, "rank": articleRank(seed, article_id)}


def readPilot(input_path: Path, seed: int) -> tuple[list[dict], set[str], set[str]]:
    reservations = {article_id: (source_hash, normalized_hash) for article_id, source_hash, normalized_hash in PILOT_RESERVATIONS}
    records = reservedPilotRecords(input_path, reservations)
    articles = [makePilotArticle(article_id, fingerprints, records[article_id], seed) for article_id, fingerprints in reservations.items()]
    normalized_texts = {article["normalized_text"] for article in articles}
    if len(normalized_texts) != len(articles):
        raise SystemExit("Pilot contains exact duplicates after protocol normalization")
    return articles, set(reservations), normalized_texts


def loadCandidates(input_path: Path, pilot_ids: set[str], pilot_texts: set[str], seed: int) -> tuple[list[dict], dict]:
    stats = {"articles_read": 0, "malformed_articles_excluded": 0, "empty_articles_excluded": 0, "exact_duplicates_excluded": 0, "pilot_articles_excluded": 0, "pilot_exact_copies_excluded": 0, "fewer_than_five_tokens_excluded": 0, "outside_length_categories_excluded": 0}
    candidates = []
    seen_ids = set()
    seen_normalized = set()
    with input_path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            stats["articles_read"] += 1
            try:
                article = json.loads(line)
            except json.JSONDecodeError:
                stats["malformed_articles_excluded"] += 1
                continue
            if not isinstance(article, dict) or not isinstance(article.get("id"), str) or not isinstance(article.get("text"), str):
                stats["malformed_articles_excluded"] += 1
                continue
            article_id = article["id"]
            if article_id in seen_ids:
                raise SystemExit(f"Duplicate article ID in train JSONL at line {line_number}: {article_id}")
            seen_ids.add(article_id)

            normalized = normalizeText(article["text"])
            if not normalized:
                stats["empty_articles_excluded"] += 1
                continue
            if article_id in pilot_ids:
                stats["pilot_articles_excluded"] += 1
                continue
            if normalized in pilot_texts:
                stats["pilot_exact_copies_excluded"] += 1
                continue
            if normalized in seen_normalized:
                stats["exact_duplicates_excluded"] += 1
                continue
            seen_normalized.add(normalized)
            normalized_hash = articleFingerprint(normalized)
            record = makeCandidate(article, normalized, normalized_hash, seed)
            if record is None:
                if len(normalized.split()) < 5:
                    stats["fewer_than_five_tokens_excluded"] += 1
                else:
                    stats["outside_length_categories_excluded"] += 1
                continue
            candidates.append(record)
    candidates.sort(key=lambda item: (item["rank"], item["id"]))
    stats["unique_eligible_articles"] = len(candidates)
    return candidates, stats


def makeCandidate(article: dict, normalized: str, normalized_hash: str, seed: int) -> dict | None:
    text = article["text"]
    token_count = len(normalized.split())
    category = categoryForCount(token_count)
    if token_count < 5 or category is None:
        return None
    return {
        "id": article["id"],
        "title": str(article.get("title") or ""),
        "text": text,
        "normalized_text": normalized,
        "token_count": token_count,
        "length_category": category[0],
        "source_row_start": article.get("source_row_start"),
        "source_row_end": article.get("source_row_end"),
        "source_text_sha256": articleFingerprint(text),
        "normalized_text_sha256": normalized_hash,
        "rank": articleRank(seed, article["id"]),
    }


def selectItems(candidates: list[dict], used_texts: set[str], split: str, role: str, count: int, category: str | None = None) -> list[dict]:
    available = [item for item in candidates if item["normalized_text"] not in used_texts and (category is None or item["length_category"] == category)]
    if len(available) < count:
        category_note = f" in category {category}" if category else ""
        raise SystemExit(f"Not enough unique articles for {split} {role}{category_note}: need {count}, have {len(available)}")
    selected = []
    for candidate in available[:count]:
        selected.append({**candidate, "split": split, "role": role})
        used_texts.add(candidate["normalized_text"])
    return selected


def selectInitial(candidates: list[dict], pilot: list[dict]) -> tuple[dict[str, list[dict]], set[str]]:
    groups = {"pilot": pilot, "development": [], "test": []}
    used_texts = {item["normalized_text"] for item in pilot}
    for split in ("development", "test"):
        for category, _, _ in CATEGORIES:
            groups[split].extend(selectItems(candidates, used_texts, split, "source", SOURCE_QUOTAS[split], category))
        groups[split].extend(selectItems(candidates, used_texts, split, "distractor", DISTRACTOR_QUOTAS[split]))
    return groups, used_texts


def makeShingles(text: str) -> set[tuple[str, ...]]:
    tokens = normalizeText(text).split()
    return {tuple(tokens[index:index + 5]) for index in range(len(tokens) - 4)}


def exactJaccard(left: set[tuple[str, ...]], right: set[tuple[str, ...]]) -> float:
    shared = len(left & right)
    union = len(left) + len(right) - shared
    return shared / union if union else 1.0


def shingleCache(groups: dict[str, list[dict]]) -> dict[str, set[tuple[str, ...]]]:
    return {item["id"]: makeShingles(item["text"]) for articles in groups.values() for item in articles}


def scanCrossOverlaps(groups: dict[str, list[dict]], shingles_by_id: dict[str, set[tuple[str, ...]]]) -> tuple[dict | None, int, float]:
    first_conflict = None
    comparisons = 0
    maximum_score = 0.0
    for left_name, right_name in combinations(ENSEMBLE_ORDER, 2):
        left_items = sorted(groups[left_name], key=lambda item: (item["rank"], item["id"]))
        right_items = sorted(groups[right_name], key=lambda item: (item["rank"], item["id"]))
        for left in left_items:
            for right in right_items:
                score = exactJaccard(shingles_by_id[left["id"]], shingles_by_id[right["id"]])
                comparisons += 1
                maximum_score = max(maximum_score, score)
                if score >= JACCARD_THRESHOLD and first_conflict is None:
                    first_conflict = {"left_group": left_name, "right_group": right_name, "left": left, "right": right, "jaccard": score}
    return first_conflict, comparisons, maximum_score


def candidateClearsOtherGroups(candidate: dict, victim_split: str, groups: dict[str, list[dict]], shingles_by_id: dict[str, set[tuple[str, ...]]]) -> bool:
    candidate_shingles = makeShingles(candidate["text"])
    for group_name, items in groups.items():
        if group_name == victim_split:
            continue
        for item in items:
            if exactJaccard(candidate_shingles, shingles_by_id[item["id"]]) >= JACCARD_THRESHOLD:
                return False
    return True


def resolveCrossOverlaps(groups: dict[str, list[dict]], candidates: list[dict], used_texts: set[str]) -> tuple[list[dict], dict]:
    replacements = []
    retired_ids = set()
    retired_hashes = set()
    shingles_by_id = shingleCache(groups)
    comparisons = 0
    final_maximum = 0.0
    while True:
        conflict, checked, final_maximum = scanCrossOverlaps(groups, shingles_by_id)
        comparisons += checked
        if conflict is None:
            break
        victim = chooseVictim(conflict)
        replacement, rejected = findReplacement(victim, candidates, groups, shingles_by_id, used_texts, retired_ids, retired_hashes)
        if replacement is None:
            raise SystemExit(f"Cannot replace {victim['id']} in {victim['split']} without a cross-set Jaccard overlap >= {JACCARD_THRESHOLD}")
        replacements.append(replacementLog(victim, replacement, conflict, rejected))
        replaceArticle(victim, replacement, groups, shingles_by_id, used_texts, retired_ids, retired_hashes)
    return replacements, {"threshold": JACCARD_THRESHOLD, "pair_comparisons": comparisons, "final_max_cross_set_jaccard": final_maximum, "cross_set_conflicts_remaining": 0}


def checkSelection(groups: dict[str, list[dict]]) -> None:
    ids = []
    normalized_texts = []
    for split in ("development", "test"):
        items = groups[split]
        sources = [item for item in items if item["role"] == "source"]
        distractors = [item for item in items if item["role"] == "distractor"]
        if len(sources) != SOURCE_QUOTAS[split] * len(CATEGORIES) or len(distractors) != DISTRACTOR_QUOTAS[split]:
            raise SystemExit(f"Final role counts do not meet the requested quotas for {split}")
        for category, _, _ in CATEGORIES:
            count = sum(item["length_category"] == category for item in sources)
            if count != SOURCE_QUOTAS[split]:
                raise SystemExit(f"Final {split} source count for {category} is {count}; expected {SOURCE_QUOTAS[split]}")
    for items in groups.values():
        ids.extend(item["id"] for item in items)
        normalized_texts.extend(item["normalized_text"] for item in items)
    if len(ids) != len(set(ids)) or len(normalized_texts) != len(set(normalized_texts)):
        raise SystemExit("Final selection contains a repeated article ID or normalized exact copy")


def chooseVictim(conflict: dict) -> dict:
    if conflict["left_group"] == "pilot":
        return conflict["right"]
    if conflict["right_group"] == "pilot":
        return conflict["left"]
    return max((conflict["left"], conflict["right"]), key=lambda item: (item["rank"], item["id"]))


def findReplacement(victim: dict, candidates: list[dict], groups: dict[str, list[dict]], shingles_by_id: dict[str, set[tuple[str, ...]]], used_texts: set[str], retired_ids: set[str], retired_hashes: set[str]) -> tuple[dict | None, int]:
    rejected = 0
    for candidate in candidates:
        if candidate["length_category"] != victim["length_category"] or candidate["id"] in retired_ids or candidate["normalized_text"] in used_texts or candidate["normalized_text_sha256"] in retired_hashes:
            continue
        if candidate["id"] == victim["id"]:
            continue
        if not candidateClearsOtherGroups(candidate, victim["split"], groups, shingles_by_id):
            rejected += 1
            continue
        return candidate, rejected
    return None, rejected


def replacementLog(victim: dict, replacement: dict, conflict: dict, rejected: int) -> dict:
    return {"split": victim["split"], "role": victim["role"], "length_category": victim["length_category"], "replaced_id": victim["id"], "replacement_id": replacement["id"], "trigger_pair": [conflict["left"]["id"], conflict["right"]["id"]], "trigger_jaccard": conflict["jaccard"], "candidate_articles_rejected_for_cross_overlap": rejected}


def replaceArticle(victim: dict, replacement: dict, groups: dict[str, list[dict]], shingles_by_id: dict[str, set[tuple[str, ...]]], used_texts: set[str], retired_ids: set[str], retired_hashes: set[str]) -> None:
    group = groups[victim["split"]]
    index = group.index(victim)
    replacement = {**replacement, "split": victim["split"], "role": victim["role"]}
    group[index] = replacement
    used_texts.remove(victim["normalized_text"])
    used_texts.add(replacement["normalized_text"])
    retired_ids.add(victim["id"])
    retired_hashes.add(victim["normalized_text_sha256"])
    shingles_by_id.pop(victim["id"], None)
    shingles_by_id[replacement["id"]] = makeShingles(replacement["text"])


def outputRecord(article: dict) -> dict:
    fields = ("id", "split", "role", "title", "text", "token_count", "length_category", "source_row_start", "source_row_end", "source_text_sha256", "normalized_text_sha256")
    return {key: article[key] for key in fields if key in article}


def articleManifest(article: dict) -> dict:
    return {key: value for key, value in outputRecord(article).items() if key != "text"}


def buildManifest(split: str, input_path: Path, input_hash: str, pilot: list[dict], items: list[dict], candidates: list[dict], stats: dict, replacements: list[dict], overlap_summary: dict, seed: int, output_paths: dict[str, Path]) -> dict:
    source_items = [item for item in items if item["role"] == "source"]
    distractor_items = [item for item in items if item["role"] == "distractor"]
    category_counts = {category[0]: sum(item["length_category"] == category[0] for item in source_items) for category in CATEGORIES}
    candidate_counts = {category[0]: sum(item["length_category"] == category[0] for item in candidates) for category in CATEGORIES}
    manifest = {
        "dataset": "Salesforce/wikitext",
        "configuration": "wikitext-103-raw-v1",
        "source_split": "train",
        "split": split,
        "input": manifestPath(input_path),
        "input_sha256": input_hash,
        "pilot_reservation": {
            "source": manifestPath(input_path),
            "fingerprints_embedded_in": manifestPath(Path(__file__).resolve()),
            "articles": [{"id": item["id"], "source_text_sha256": item["source_text_sha256"], "normalized_text_sha256": item["normalized_text_sha256"]} for item in pilot],
        },
        "pilot_ids_excluded": [item["id"] for item in pilot],
        "seed": seed,
        "selection_method": "Ascending SHA-256 rank of seed and article ID; first train occurrence retained per exact normalized text.",
        "rank_definition": "SHA-256 of UTF-8(seed + NUL + article ID)",
        "normalization": NORMALIZATION,
        "token_count_definition": "Whitespace-separated token count after Unicode NFC normalization and casefolding.",
        "source_length_quotas": SOURCE_QUOTAS[split],
        "source_category_counts": category_counts,
        "distractor_count": len(distractor_items),
        "eligible_candidate_counts_by_category": candidate_counts,
        "source_filter_counts": stats,
        "roles": {"sources": [item["id"] for item in source_items], "distractors": [item["id"] for item in distractor_items]},
        "articles": [articleManifest(item) for item in items],
        "cross_set_jaccard_check": {
            **overlap_summary,
            "ensembles_checked": ["pilot", "development", "test"],
            "method": "Exact Jaccard over sets of textual five-token shingles after protocol normalization.",
            "replacements": replacements,
        },
        "distractor_label_note": "Distractors are original articles without generated variants; they are not assumed negative and receive labels only from later exact Jaccard computation.",
        "selection_rules": [
            "Collapse exact normalized copies across the train input to one representative.",
            "Exclude the six pilot articles and every train article with matching normalized text.",
            "Use only complete articles with 300 to 1,500 normalized whitespace tokens.",
            "Select required source counts within the three protocol length bands.",
            "Keep normalized texts unique across source and distractor roles and development and test.",
            "Require cross-set exact Jaccard below 0.70 among pilot, development and test; replace conflicts deterministically.",
            "Fail without writing outputs if any requested quota cannot be met.",
        ],
        "outputs": {name: manifestPath(path) for name, path in output_paths.items()},
    }
    return manifest


def writeJsonl(path: Path, articles: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for article in articles:
            stream.write(json.dumps(outputRecord(article), ensure_ascii=False) + "\n")


def writeSplit(split: str, output_dir: Path, input_path: Path, input_hash: str, pilot: list[dict], items: list[dict], candidates: list[dict], stats: dict, replacements: list[dict], overlap_summary: dict, seed: int) -> None:
    source_path = output_dir / "sources.jsonl"
    distractor_path = output_dir / "distractors.jsonl"
    manifest_path = output_dir / "selection_manifest.json"
    output_paths = {"sources": source_path, "distractors": distractor_path, "manifest": manifest_path}
    output_dir.mkdir(parents=True, exist_ok=True)
    writeJsonl(source_path, [item for item in items if item["role"] == "source"])
    writeJsonl(distractor_path, [item for item in items if item["role"] == "distractor"])
    manifest = buildManifest(split, input_path, input_hash, pilot, items, candidates, stats, replacements, overlap_summary, seed, output_paths)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ensureOutputsAvailable(benchmark_dir: Path, overwrite: bool) -> None:
    output_names = ("sources.jsonl", "distractors.jsonl", "selection_manifest.json")
    existing = [benchmark_dir / split / name for split in ("development", "test") for name in output_names if (benchmark_dir / split / name).exists()]
    if existing and not overwrite:
        raise SystemExit(f"Benchmark outputs already exist; pass --overwrite to replace these files: {', '.join(map(str, existing))}")


def main() -> None:
    args = parseArgs()
    input_path = args.input.resolve()
    benchmark_dir = args.benchmark_dir.resolve()
    if not input_path.is_file():
        raise SystemExit(f"Train JSONL file does not exist: {input_path}")
    ensureOutputsAvailable(benchmark_dir, args.overwrite)
    pilot, pilot_ids, pilot_texts = readPilot(input_path, args.seed)
    candidates, stats = loadCandidates(input_path, pilot_ids, pilot_texts, args.seed)
    groups, used_texts = selectInitial(candidates, pilot)
    replacements, overlap_summary = resolveCrossOverlaps(groups, candidates, used_texts)
    checkSelection(groups)
    input_hash = fileFingerprint(input_path)
    for split in ("development", "test"):
        split_items = groups[split]
        output_dir = benchmark_dir / split
        writeSplit(split, output_dir, input_path, input_hash, pilot, split_items, candidates, stats, replacements, overlap_summary, args.seed)
        source_count = sum(item["role"] == "source" for item in split_items)
        distractor_count = sum(item["role"] == "distractor" for item in split_items)
        print(f"{split}: wrote {source_count} sources and {distractor_count} distractors to {output_dir}")
    print(f"Resolved {len(replacements)} cross-set overlaps; final maximum Jaccard: {overlap_summary['final_max_cross_set_jaccard']:.6f}")


if __name__ == "__main__":
    main()
