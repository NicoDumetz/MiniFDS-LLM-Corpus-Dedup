# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : results.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

from __future__ import annotations
import csv
import itertools
import math
import statistics
from pathlib import Path

THRESHOLDS = (0.70, 0.80, 0.90)


def canonicalPair(left_id: str, right_id: str) -> tuple[str, str]:
    if left_id == right_id:
        raise ValueError(f"self-pair is not allowed: {left_id}")
    return tuple(sorted((left_id, right_id)))

def readPairScores(path: Path, document_ids: set[str], score_field: str) -> dict[tuple[str, str], float]:
    pairs = {}
    errors = []
    with path.open(encoding="utf-8", newline="") as input_file:
        reader = csv.DictReader(input_file)
        required = {"left_id", "right_id", score_field}
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f"{path}: expected CSV columns {sorted(required)}")
        for row_number, row in enumerate(reader, 2):
            left_id, right_id = row.get("left_id"), row.get("right_id")
            if left_id not in document_ids or right_id not in document_ids:
                errors.append(f"{path}:{row_number}: unknown document ID")
                continue
            try:
                key = canonicalPair(left_id, right_id)
                score = float(row[score_field])
            except (ValueError, TypeError, KeyError) as error:
                errors.append(f"{path}:{row_number}: invalid pair or score: {error}")
                continue
            if not math.isfinite(score) or not 0.0 <= score <= 1.0:
                errors.append(f"{path}:{row_number}: score must be finite and in [0, 1]")
                continue
            if key in pairs:
                errors.append(f"{path}:{row_number}: duplicate unordered pair {key}")
                continue
            pairs[key] = score
    expected = {tuple(pair) for pair in itertools.combinations(sorted(document_ids), 2)}
    missing = expected - pairs.keys()
    unexpected = pairs.keys() - expected
    if missing:
        errors.append(f"{path}: missing {len(missing)} expected pairs")
    if unexpected:
        errors.append(f"{path}: contains {len(unexpected)} unexpected pairs")
    if errors:
        raise ValueError("\n".join(errors[:30]))
    return pairs

def verifyExactScores(exact_scores: dict, reference: dict, tolerance: float = 1e-12) -> float:
    if exact_scores.keys() != reference.keys():
        raise ValueError("exact and reference pair sets differ")
    maximum_error = max((abs(exact_scores[pair] - reference[pair]) for pair in reference), default=0.0)
    if maximum_error > tolerance:
        raise ValueError(f"exact Jaccard differs from reference by {maximum_error:.17g}, tolerance is {tolerance:.1e}")
    return maximum_error

def calculateErrorMetrics(pairs: list[tuple[float, float]]) -> dict:
    errors = [estimate - exact for estimate, exact in pairs]
    absolute = [abs(error) for error in errors]
    if not errors:
        return {"count": 0, "mae": None, "rmse": None, "maximum_absolute_error": None, "mean_signed_error": None}
    return {
        "count": len(errors),
        "mae": statistics.mean(absolute),
        "rmse": math.sqrt(statistics.mean(error * error for error in errors)),
        "maximum_absolute_error": max(absolute),
        "mean_signed_error": statistics.mean(errors),
    }

def evaluateMinHash(reference: dict, estimates: dict) -> dict:
    ordered_pairs = sorted(reference)
    exact = [reference[pair] for pair in ordered_pairs]
    predicted = [estimates[pair] for pair in ordered_pairs]
    result = {"overall_error": calculateErrorMetrics(list(zip(predicted, exact))), "thresholds": {}}
    for threshold in THRESHOLDS:
        positive_pairs = [(prediction, truth) for prediction, truth in zip(predicted, exact) if truth >= threshold]
        tp = sum(truth >= threshold and prediction >= threshold for prediction, truth in zip(predicted, exact))
        fp = sum(truth < threshold and prediction >= threshold for prediction, truth in zip(predicted, exact))
        fn = sum(truth >= threshold and prediction < threshold for prediction, truth in zip(predicted, exact))
        tn = len(exact) - tp - fp - fn
        precision = tp / (tp + fp) if tp + fp else None
        recall = tp / (tp + fn) if tp + fn else None
        f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else None
        result["thresholds"][f"{threshold:.2f}"] = {
            "positive_count": len(positive_pairs), "positive_error": calculateErrorMetrics(positive_pairs),
            "tp": tp, "fp": fp, "tn": tn, "fn": fn, "precision": precision, "recall": recall, "f1": f1,
        }
    return result
