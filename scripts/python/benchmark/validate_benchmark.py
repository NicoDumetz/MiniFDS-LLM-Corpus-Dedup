# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : validate_benchmark.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Wednesday December 02 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
import unicodedata
from itertools import combinations
from pathlib import Path


TRANSFORMATIONS = ("A", "B", "C", "D")
THRESHOLDS = (0.70, 0.80, 0.90)
CATEGORIES = (("300-600", 300, 600), ("601-1000", 601, 1000), ("1001-1500", 1001, 1500))
ARTICLE_FIELDS = ("id", "split", "role", "title", "text", "token_count", "length_category", "source_text_sha256", "normalized_text_sha256")
VARIANT_FIELDS = ("source_id", "variant_type", "text")
SOURCE_VARIANT_COLUMNS = ("source_id", "variant_type", "source_structurally_valid", "variant_structurally_valid", "source_token_count", "variant_token_count", "token_count_ratio", "shared_shingles", "union_shingles", "jaccard", "normalized_exact_copy", "positive_0.70", "positive_0.80", "positive_0.90", "structural_validation_errors")
PAIR_COLUMNS = ("left_id", "left_kind", "right_id", "right_kind", "left_token_count", "right_token_count", "shared_shingles", "union_shingles", "jaccard", "normalized_exact_copy", "positive_0.70", "positive_0.80", "positive_0.90")

def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate a benchmark split and compute exact five-token-shingle Jaccard scores.")
    parser.add_argument("--input-dir", type=Path, required=True, help="Split directory containing the selection manifest and JSONL files.")
    parser.add_argument("--results-dir", type=Path, required=True, help="Directory where the three validation outputs will be written.")
    return parser.parse_args()


def normalizeText(text: str) -> list[str]:
    return unicodedata.normalize("NFC", text).casefold().split()


def normalizedTextHash(tokens: list[str]) -> str:
    return hashlib.sha256(" ".join(tokens).encode("utf-8")).hexdigest()


def shingles(tokens: list[str]) -> set[tuple[str, ...]]:
    return {tuple(tokens[index:index + 5]) for index in range(len(tokens) - 4)}


def jaccard(left: set[tuple[str, ...]], right: set[tuple[str, ...]]) -> tuple[int, int, float]:
    shared = len(left & right)
    union = len(left) + len(right) - shared
    return shared, union, shared / union if union else 1.0


def safeId(article_id: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", article_id))


def addError(errors: list[dict], path: Path, message: str, article_id: str | None = None) -> None:
    error = {"path": str(path), "error": message}
    if article_id is not None:
        error["id"] = article_id
    errors.append(error)


def readManifest(input_dir: Path, errors: list[dict]) -> dict:
    path = input_dir / "selection_manifest.json"
    if not path.is_file():
        addError(errors, path, "selection manifest is missing")
        return {}
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, OSError) as error:
        addError(errors, path, f"cannot read valid JSON: {error}")
        return {}
    if not isinstance(manifest, dict):
        addError(errors, path, "manifest root must be a JSON object")
        return {}
    return manifest


def declaredIds(manifest: dict, role: str, manifest_path: Path, errors: list[dict]) -> set[str]:
    roles = manifest.get("roles")
    values = roles.get(role) if isinstance(roles, dict) else None
    if not isinstance(values, list) or any(not isinstance(value, str) or not value for value in values):
        addError(errors, manifest_path, f"manifest roles.{role} must be a list of nonempty IDs")
        return set()
    if len(values) != len(set(values)):
        addError(errors, manifest_path, f"manifest roles.{role} contains duplicate IDs")
    for article_id in values:
        if not safeId(article_id):
            addError(errors, manifest_path, f"unsafe article ID in roles.{role}: {article_id}")
    return set(values)


def readJsonl(path: Path, errors: list[dict]) -> list[dict]:
    records = []
    if not path.is_file():
        addError(errors, path, "JSONL input file is missing")
        return records
    try:
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as error:
                    addError(errors, path, f"invalid JSON on line {line_number}: {error}")
                    continue
                if not isinstance(record, dict):
                    addError(errors, path, f"line {line_number} must contain a JSON object")
                    continue
                record["_line_number"] = line_number
                records.append(record)
    except (OSError, UnicodeDecodeError) as error:
        addError(errors, path, f"cannot read JSONL file: {error}")
    return records


def manifestArticles(manifest: dict, manifest_path: Path, errors: list[dict]) -> dict[str, dict]:
    entries = manifest.get("articles")
    if not isinstance(entries, list):
        addError(errors, manifest_path, "manifest articles must be a list")
        return {}
    by_id = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            addError(errors, manifest_path, "manifest article entry must be an object with a string ID")
            continue
        article_id = entry["id"]
        if article_id in by_id:
            addError(errors, manifest_path, "manifest contains duplicate article metadata", article_id)
            continue
        by_id[article_id] = entry
    return by_id


def validateArticle(record: dict, expected_role: str, expected_split: str | None, path: Path, errors: list[dict]) -> tuple[list[str] | None, list[str]]:
    article_id = record.get("id")
    local_errors = []
    if not isinstance(article_id, str) or not article_id:
        local_errors.append("id must be a nonempty string")
        article_id = None
    elif not safeId(article_id):
        local_errors.append("id contains unsafe filename characters")
    for field in ARTICLE_FIELDS:
        if field not in record:
            local_errors.append(f"missing required field: {field}")
    if record.get("role") != expected_role:
        local_errors.append(f"role must be {expected_role!r}")
    if expected_split is not None and record.get("split") != expected_split:
        local_errors.append(f"split must match manifest value {expected_split!r}")
    if not isinstance(record.get("title"), str):
        local_errors.append("title must be a string")

    text = record.get("text")
    if not isinstance(text, str) or not text.strip():
        local_errors.append("text must be a nonempty string")
        tokens = None
    else:
        tokens = normalizeText(text)
        if len(tokens) < 5:
            local_errors.append("text has fewer than five normalized tokens")
        raw_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if record.get("source_text_sha256") != raw_hash:
            local_errors.append("source-text SHA-256 does not match text")
        if record.get("normalized_text_sha256") != normalizedTextHash(tokens):
            local_errors.append("normalized-text SHA-256 does not match text")
        if isinstance(record.get("token_count"), bool) or record.get("token_count") != len(tokens):
            local_errors.append("token_count does not match normalized text")

    if not isinstance(record.get("length_category"), str):
        local_errors.append("length_category must be a string")
    elif tokens is not None:
        category = next((item[0] for item in CATEGORIES if item[1] <= len(tokens) <= item[2]), None)
        if category is None or record["length_category"] != category:
            local_errors.append("length_category does not match normalized token count")

    for field in ("source_row_start", "source_row_end"):
        value = record.get(field)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            local_errors.append(f"{field} must be an integer or null")
    for message in local_errors:
        addError(errors, path, message, article_id)
    return tokens, local_errors


def checkManifestEntry(record: dict, metadata: dict | None, role: str, manifest_path: Path, errors: list[dict]) -> None:
    article_id = record.get("id")
    if metadata is None:
        addError(errors, manifest_path, "article metadata is missing from manifest", article_id if isinstance(article_id, str) else None)
        return
    if metadata.get("role") != role:
        addError(errors, manifest_path, f"article metadata role must be {role!r}", article_id)
    for field in ("token_count", "source_text_sha256", "normalized_text_sha256", "length_category"):
        if metadata.get(field) != record.get(field):
            addError(errors, manifest_path, f"article metadata {field} does not match JSONL record", article_id)


def loadArticleFile(input_dir: Path, filename: str, role: str, declared_ids: set[str], metadata: dict[str, dict], expected_split: str | None, errors: list[dict], documents: dict[str, dict], original_texts: dict[tuple[str, ...], str], exact_original_pairs: list[dict]) -> tuple[set[str], dict[str, list[str]]]:
    path = input_dir / filename
    records = readJsonl(path, errors)
    actual_ids = set()
    record_errors = {}
    for record in records:
        article_id = record.get("id")
        if isinstance(article_id, str):
            if article_id in actual_ids:
                addError(errors, path, "duplicate article ID in JSONL file", article_id)
            actual_ids.add(article_id)
        tokens, local_errors = validateArticle(record, role, expected_split, path, errors)
        record_key = article_id if isinstance(article_id, str) else f"<invalid-id-line-{record.get('_line_number', 0)}>"
        record_errors[record_key] = local_errors
        if isinstance(article_id, str):
            checkManifestEntry(record, metadata.get(article_id), role, input_dir / "selection_manifest.json", errors)
            if article_id not in declared_ids:
                addError(errors, path, "article ID is not declared for this role in the manifest", article_id)
        if tokens is None or len(tokens) < 5 or not isinstance(article_id, str):
            continue
        doc_id = f"{role}:{article_id}"
        documents[doc_id] = makeDocument(doc_id, role, tokens)
        token_key = tuple(tokens)
        if token_key in original_texts:
            exact_original_pairs.append({"left_id": original_texts[token_key], "right_id": doc_id, "left_kind": original_texts[token_key].split(":", 1)[0], "right_kind": role})
        else:
            original_texts[token_key] = doc_id
    for article_id in sorted(declared_ids - actual_ids):
        addError(errors, path, "manifest-declared article is missing from JSONL", article_id)
    return actual_ids, record_errors


def makeDocument(document_id: str, kind: str, tokens: list[str]) -> dict:
    return {"id": document_id, "kind": kind, "tokens": tokens, "shingles": shingles(tokens)}


def validateVariant(record: object, source_id: str, variant_type: str, path: Path, source_available: bool) -> tuple[dict | None, list[str]]:
    local_errors = []
    if not isinstance(record, dict):
        return None, ["JSON root must be an object"]
    for field in VARIANT_FIELDS:
        if field not in record:
            local_errors.append(f"missing required field: {field}")
    if not isinstance(record.get("source_id"), str):
        local_errors.append("source_id must be a string")
    if not isinstance(record.get("variant_type"), str):
        local_errors.append("variant_type must be a string")
    if record.get("source_id") != source_id or record.get("variant_type") != variant_type:
        local_errors.append("JSON identifiers do not match the expected filename")
    text = record.get("text")
    tokens = normalizeText(text) if isinstance(text, str) else []
    if not isinstance(text, str) or not text.strip():
        local_errors.append("text must be a nonempty string")
    elif len(tokens) < 5:
        local_errors.append("text has fewer than five normalized tokens")
    if not source_available:
        local_errors.append("source article is unavailable for this variant")
    if local_errors:
        return None, local_errors
    return makeDocument(f"variant:{source_id}_{variant_type}", "variant", tokens), []


def loadVariants(input_dir: Path, variant_dir: Path, source_ids: set[str], source_docs: dict[str, dict], errors: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    expected_paths = {f"{article_id}_{kind}.json": (article_id, kind) for article_id in source_ids for kind in TRANSFORMATIONS if safeId(article_id)}
    variant_results = []
    variant_structural_errors = []
    documents = []
    if not variant_dir.is_dir():
        addError(errors, variant_dir, "variants directory is missing")
    else:
        for child in sorted(variant_dir.iterdir()):
            if not child.is_file() or child.name not in expected_paths:
                addError(errors, child, "unexpected file or directory in variants folder")
    for filename, (source_id, variant_type) in expected_paths.items():
        path = variant_dir / filename
        local_errors = []
        document = None
        if not path.is_file():
            local_errors.append("variant file is missing")
        else:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                document, local_errors = validateVariant(record, source_id, variant_type, path, f"source:{source_id}" in source_docs)
            except (json.JSONDecodeError, UnicodeDecodeError, OSError) as error:
                local_errors.append(f"cannot read valid JSON: {error}")
        result = {"source_id": source_id, "variant_type": variant_type, "path": str(path), "valid": not local_errors, "errors": local_errors}
        variant_results.append(result)
        if document is not None:
            documents.append(document)
        for message in local_errors:
            addError(errors, path, message, source_id)
            variant_structural_errors.append({"source_id": source_id, "variant_type": variant_type, "path": str(path), "error": message})
    return variant_results, variant_structural_errors, documents


def pairScore(left: dict, right: dict) -> dict:
    shared, union, score = jaccard(left["shingles"], right["shingles"])
    exact_copy = left["tokens"] == right["tokens"]
    row = {
        "left_id": left["id"], "left_kind": left["kind"],
        "right_id": right["id"], "right_kind": right["kind"],
        "left_token_count": len(left["tokens"]), "right_token_count": len(right["tokens"]),
        "shared_shingles": shared, "union_shingles": union, "jaccard": score,
        "normalized_exact_copy": exact_copy,
    }
    row.update({f"positive_{threshold:.2f}": score >= threshold for threshold in THRESHOLDS})
    return row


def scoreSourceVariants(variant_results: list[dict], documents: dict[str, dict], source_errors: dict[str, list[str]]) -> list[dict]:
    rows = []
    for variant in variant_results:
        source_id = variant["source_id"]
        source = documents.get(f"source:{source_id}")
        result = {
            "source_id": source_id,
            "variant_type": variant["variant_type"],
            "source_structurally_valid": not source_errors.get(source_id, ["source unavailable"]),
            "variant_structurally_valid": variant["valid"],
            "source_token_count": len(source["tokens"]) if source else "",
        }
        variant_doc = documents.get(f"variant:{source_id}_{variant['variant_type']}")
        if source is None or variant_doc is None:
            result.update({field: "" for field in ("variant_token_count", "token_count_ratio", "shared_shingles", "union_shingles", "jaccard", "normalized_exact_copy", "positive_0.70", "positive_0.80", "positive_0.90")})
        else:
            score = pairScore(source, variant_doc)
            result.update({"variant_token_count": score["right_token_count"], "token_count_ratio": score["right_token_count"] / score["left_token_count"], "shared_shingles": score["shared_shingles"], "union_shingles": score["union_shingles"], "jaccard": score["jaccard"], "normalized_exact_copy": score["normalized_exact_copy"]})
            result.update({f"positive_{threshold:.2f}": score[f"positive_{threshold:.2f}"] for threshold in THRESHOLDS})
        combined_errors = source_errors.get(source_id, []) + variant["errors"]
        result["structural_validation_errors"] = "; ".join(combined_errors)
        rows.append(result)
    return rows


def allPairScores(documents: dict[str, dict]) -> list[dict]:
    ordered = [documents[key] for key in sorted(documents)]
    return [pairScore(left, right) for left, right in combinations(ordered, 2)]


def countPositivePairs(pair_rows: list[dict]) -> dict[str, dict[str, int]]:
    counts = {}
    for threshold in THRESHOLDS:
        positives = [row for row in pair_rows if row["jaccard"] >= threshold]
        counts[f"{threshold:.2f}"] = {"inclusive_positive_pairs": len(positives), "non_exact_positive_pairs": sum(not row["normalized_exact_copy"] for row in positives)}
    return counts


def writeCsv(path: Path, rows: list[dict], columns: tuple[str, ...]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def validateBenchmark(input_dir: Path, results_dir: Path) -> tuple[int, dict]:
    structural_errors = []
    integrity_errors = []
    expected_inputs = {"selection_manifest.json", "generation_manifest.json", "sources.jsonl", "distractors.jsonl", "variants"}
    for child in input_dir.iterdir():
        if child.name not in expected_inputs:
            addError(structural_errors, child, "unexpected file or directory in benchmark input folder")
    manifest_path = input_dir / "selection_manifest.json"
    manifest = readManifest(input_dir, structural_errors)
    declared_sources = declaredIds(manifest, "sources", manifest_path, structural_errors)
    declared_distractors = declaredIds(manifest, "distractors", manifest_path, structural_errors)
    metadata = manifestArticles(manifest, manifest_path, structural_errors)
    split = manifest.get("split") if isinstance(manifest.get("split"), str) else input_dir.name
    if not isinstance(manifest.get("split"), str):
        addError(structural_errors, manifest_path, "manifest split must be a string")

    documents = {}
    original_texts = {}
    exact_original_pairs = []
    source_ids, source_errors = loadArticleFile(input_dir, "sources.jsonl", "source", declared_sources, metadata, split, structural_errors, documents, original_texts, exact_original_pairs)
    distractor_ids, distractor_errors = loadArticleFile(input_dir, "distractors.jsonl", "distractor", declared_distractors, metadata, split, structural_errors, documents, original_texts, exact_original_pairs)
    for error in structural_errors:
        message = error["error"].casefold()
        if "sha-256" in message or "sha256" in message:
            integrity_errors.append({"path": error["path"], "id": error.get("id"), "error": error["error"]})
    if source_ids != declared_sources:
        addError(structural_errors, manifest_path, "source IDs in manifest do not match sources.jsonl")
    if distractor_ids != declared_distractors:
        addError(structural_errors, manifest_path, "distractor IDs in manifest do not match distractors.jsonl")
    if source_ids & distractor_ids:
        for article_id in sorted(source_ids & distractor_ids):
            addError(structural_errors, input_dir, "article ID appears in both source and distractor roles", article_id)
    actual_metadata_ids = set(metadata)
    if actual_metadata_ids != declared_sources | declared_distractors:
        addError(structural_errors, manifest_path, "manifest article metadata IDs do not match its role ID lists")

    expected_source_ids = declared_sources | source_ids
    variant_results, variant_errors, variant_docs = loadVariants(input_dir, input_dir / "variants", expected_source_ids, documents, structural_errors)
    for document in variant_docs:
        documents[document["id"]] = document
    source_errors_by_id = {**source_errors, **distractor_errors}
    source_variant_rows = scoreSourceVariants(variant_results, documents, source_errors_by_id)
    pair_rows = allPairScores(documents)
    threshold_counts = countPositivePairs(pair_rows)
    exact_pair_count = sum(row["normalized_exact_copy"] for row in pair_rows)
    for pair in exact_original_pairs:
        integrity_errors.append({**pair, "error": "selected original articles are exact normalized copies"})
    expected_variant_count = len(expected_source_ids) * len(TRANSFORMATIONS)
    missing_variant_count = sum("variant file is missing" in result["errors"] for result in variant_results)
    invalid_variant_count = sum(not result["valid"] and "variant file is missing" not in result["errors"] for result in variant_results)
    expected_document_count = len(expected_source_ids) + len(declared_distractors) + expected_variant_count
    structural_valid = not structural_errors
    data_integrity_valid = not integrity_errors
    report = {
        "input_dir": str(input_dir),
        "split": split,
        "source_count": len(source_ids),
        "distractor_count": len(distractor_ids),
        "expected_variant_count": expected_variant_count,
        "valid_variant_count": sum(result["valid"] for result in variant_results),
        "missing_variant_count": missing_variant_count,
        "invalid_variant_count": invalid_variant_count,
        "unexpected_variant_file_count": sum("unexpected file or directory" in error["error"] for error in structural_errors),
        "expected_document_count": expected_document_count,
        "scored_document_count": len(documents),
        "all_pair_count": len(pair_rows),
        "structural_validity": {"valid": structural_valid, "error_count": len(structural_errors), "errors": structural_errors},
        "data_integrity": {"valid": data_integrity_valid, "error_count": len(integrity_errors), "errors": integrity_errors},
        "normalized_exact_copies": {"all_document_pair_count": exact_pair_count, "selected_original_pairs": exact_original_pairs, "source_variant_pairs": [{"source_id": row["source_id"], "variant_type": row["variant_type"]} for row in source_variant_rows if row["normalized_exact_copy"] is True]},
        "similarity_thresholds": list(THRESHOLDS),
        "positive_pair_counts": threshold_counts,
        "source_variant_score_count": len(source_variant_rows),
        "jaccard_method": "Exact Jaccard over sets of five consecutive tokens after Unicode NFC normalization, casefolding and whitespace tokenization.",
        "distractor_label_note": "Distractors are not treated as negatives; their pair labels come only from exact Jaccard scores.",
        "quality_review_note": "Structural and similarity checks do not certify factual fidelity or coherence.",
    }
    writeResults(results_dir, source_variant_rows, pair_rows, report)
    print(f"{split}: {report['valid_variant_count']}/{expected_variant_count} variants valid; {len(pair_rows)} pairs scored.")
    print(f"Structural validity: {'valid' if structural_valid else 'invalid'}; data integrity: {'valid' if data_integrity_valid else 'invalid'}; outputs written to {results_dir}")
    return (0 if structural_valid and data_integrity_valid else 1), report


def writeResults(results_dir: Path, source_variant_rows: list[dict], pair_rows: list[dict], report: dict) -> None:
    results_dir.mkdir(parents=True, exist_ok=True)
    writeCsv(results_dir / "source_variant_scores.csv", source_variant_rows, SOURCE_VARIANT_COLUMNS)
    writeCsv(results_dir / "all_pair_scores.csv", pair_rows, PAIR_COLUMNS)
    (results_dir / "validation_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    args = parseArgs()
    input_dir = args.input_dir.resolve()
    results_dir = args.results_dir.resolve()
    if not input_dir.is_dir():
        raise SystemExit(f"Input directory does not exist: {input_dir}")
    if results_dir == input_dir or input_dir in results_dir.parents:
        raise SystemExit("Results directory must be outside the input directory")
    exit_code, _ = validateBenchmark(input_dir, results_dir)
    if exit_code:
        raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
