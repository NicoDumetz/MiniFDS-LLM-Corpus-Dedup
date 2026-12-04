# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : inputs.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

from __future__ import annotations
import json
import re
from pathlib import Path

VARIANT_TYPES = ("A", "B", "C", "D")

def loadJsonLines(path: Path, expected_role: str) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as input_file:
        for line_number, line in enumerate(input_file, 1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"{path}:{line_number}: invalid JSON: {error}") from error
            valid_id = isinstance(record, dict) and isinstance(record.get("id"), str)
            valid_id = valid_id and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", record["id"])
            valid_fields = isinstance(record, dict) and isinstance(record.get("text"), str) and isinstance(record.get("title"), str)
            valid_fields = valid_fields and isinstance(record.get("split"), str) and type(record.get("token_count")) is int
            valid_fields = valid_fields and isinstance(record.get("length_category"), str)
            if not valid_id or not valid_fields or record.get("role") != expected_role:
                raise ValueError(f"{path}:{line_number}: invalid {expected_role} record")
            if not record["text"].strip():
                raise ValueError(f"{path}:{line_number}: text must be nonempty")
            records.append(record)
    return records

def expectedDocuments(input_dir: Path) -> list[str]:
    sources_path = input_dir / "sources.jsonl"
    distractors_path = input_dir / "distractors.jsonl"
    manifest_path = input_dir / "selection_manifest.json"
    sources = loadJsonLines(sources_path, "source")
    distractors = loadJsonLines(distractors_path, "distractor")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read selection manifest {manifest_path}: {error}") from error
    if not isinstance(manifest, dict) or not isinstance(manifest.get("roles"), dict):
        raise ValueError(f"{manifest_path}: expected a roles object")
    source_ids = [record["id"] for record in sources]
    distractor_ids = [record["id"] for record in distractors]
    ids = [f"source:{document_id}" for document_id in source_ids]
    ids.extend(f"distractor:{document_id}" for document_id in distractor_ids)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate document identifiers in sources or distractors")
    for role, actual in (("sources", source_ids), ("distractors", distractor_ids)):
        declared = manifest["roles"].get(role)
        valid_ids = isinstance(declared, list) and all(isinstance(item, str) for item in declared)
        if not valid_ids or set(declared) != set(actual) or len(set(declared)) != len(declared):
            raise ValueError(f"{manifest_path}: roles.{role} does not match its JSONL")
    for source_id in source_ids:
        for variant_type in VARIANT_TYPES:
            path = input_dir / "variants" / f"{source_id}_{variant_type}.json"
            try:
                variant = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError(f"cannot read expected variant {path}: {error}") from error
            valid_variant = isinstance(variant, dict) and variant.get("source_id") == source_id and variant.get("variant_type") == variant_type
            if not valid_variant or not isinstance(variant.get("text"), str) or not variant["text"].strip():
                raise ValueError(f"{path}: invalid variant record")
            ids.append(f"variant:{source_id}_{variant_type}")
    if len(set(ids)) != len(ids):
        raise ValueError("document identifiers are not unique")
    return ids
