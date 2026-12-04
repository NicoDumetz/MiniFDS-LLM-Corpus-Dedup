# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : evaluate_minhash_results.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

from __future__ import annotations
import argparse
import csv
from pathlib import Path
from inputs import expectedDocuments
from results import calculateErrorMetrics, evaluateMinHash, readPairScores, verifyExactScores
from timings import printTimingTable, readTimings, timingSummary

EXACT_PHASES = ("input_loading", "shared_preprocessing", "exact_pair_comparison", "total_exact_computation", "output_writing", "total_runtime")
MINHASH_PHASES = ("input_loading", "shared_preprocessing", "minhash_signature_construction", "minhash_pair_comparison", "total_minhash_computation", "output_writing", "total_runtime")


def parseArgs() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare exact Jaccard and MinHash on the development benchmark.")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--method", choices=("exact", "minhash", "both"), default="both")
    parser.add_argument("--pairs", type=Path)
    parser.add_argument("--exact-pairs", type=Path)
    parser.add_argument("--timing-files", type=Path, nargs="*")
    parser.add_argument("--exact-timing-files", type=Path, nargs="*")
    parser.add_argument("--signature-size", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeats", type=int, default=1)
    return parser.parse_args()


def validateDevelopmentInput(args: argparse.Namespace) -> tuple[set[str], dict]:
    document_ids = expectedDocuments(args.input_dir)
    if len(document_ids) != 200:
        raise ValueError(f"expected 200 development documents, found {len(document_ids)}")
    pair_count = len(document_ids) * (len(document_ids) - 1) // 2
    if pair_count != 19900:
        raise ValueError(f"expected 19,900 unordered pairs, found {pair_count}")
    document_id_set = set(document_ids)
    reference = readPairScores(args.reference, document_id_set, "jaccard")
    if len(reference) != pair_count:
        raise ValueError("reference pair count does not match the development documents")
    print(f"Development: {len(document_ids)} documents, {pair_count:,} pairs; signature={args.signature_size}, seed={args.seed}.")
    return document_id_set, reference


def runExactEvaluation(args: argparse.Namespace, document_ids: set[str], reference: dict) -> dict:
    if args.exact_pairs is None or len(args.exact_timing_files or []) != args.repeats:
        raise ValueError("exact mode requires exact pair output and timing files for every repetition")
    exact_scores = readPairScores(args.exact_pairs, document_ids, "exact_jaccard")
    maximum_error = verifyExactScores(exact_scores, reference)
    runs = readTimings(args.exact_timing_files, "exact")
    summary = timingSummary(runs, EXACT_PHASES)
    print(f"Exact Jaccard verified: {len(exact_scores):,} pairs; max error={maximum_error:.1e} (tolerance 1e-12).")
    printTimingTable("exact Jaccard", summary)
    return summary


def printMinHashMetrics(metrics: dict) -> None:
    overall = metrics["overall_error"]
    print(f"\nMinHash score error over all pairs: MAE={overall['mae']:.6f}, RMSE={overall['rmse']:.6f}.")
    print("Threshold | Exact positives | TP FP TN FN | Precision Recall F1 | Positive-pair MAE / RMSE")
    for threshold, result in metrics["thresholds"].items():
        error = result["positive_error"]
        precision = "null" if result["precision"] is None else f"{result['precision']:.4f}"
        recall = "null" if result["recall"] is None else f"{result['recall']:.4f}"
        f1 = "null" if result["f1"] is None else f"{result['f1']:.4f}"
        mae = "null" if error["mae"] is None else f"{error['mae']:.6f}"
        rmse = "null" if error["rmse"] is None else f"{error['rmse']:.6f}"
        print(f"  {threshold} | {result['positive_count']} | {result['tp']} {result['fp']} {result['tn']} {result['fn']} | {precision} {recall} {f1} | {mae} / {rmse}")


def runMinHashEvaluation(args: argparse.Namespace, document_ids: set[str], reference: dict) -> dict:
    if args.pairs is None or len(args.timing_files or []) != args.repeats:
        raise ValueError("MinHash mode requires pair output and timing files for every repetition")
    estimates = readPairScores(args.pairs, document_ids, "estimated_jaccard")
    if estimates.keys() != reference.keys():
        raise ValueError("MinHash and reference pair sets differ")
    runs = readTimings(args.timing_files, "minhash")
    summary = timingSummary(runs, MINHASH_PHASES)
    printMinHashMetrics(evaluateMinHash(reference, estimates))
    printTimingTable("MinHash", summary)
    return summary


def printRatios(exact: dict, minhash: dict) -> None:
    pair_ratio = exact["exact_pair_comparison"]["median"] / minhash["minhash_pair_comparison"]["median"]
    total_ratio = exact["total_exact_computation"]["median"] / minhash["total_minhash_computation"]["median"]
    print("\nExact / MinHash time ratios:")
    print(f"  Pair comparisons: {pair_ratio:.3f}")
    print(f"  Total computation: {total_ratio:.3f}")
    print("  A ratio below 1 means MinHash is slower for that measurement.")


def main() -> int:
    args = parseArgs()
    try:
        document_ids, reference = validateDevelopmentInput(args)
        exact = runExactEvaluation(args, document_ids, reference) if args.method in {"exact", "both"} else None
        minhash = runMinHashEvaluation(args, document_ids, reference) if args.method in {"minhash", "both"} else None
        if args.method == "both":
            printRatios(exact, minhash)
        return 0
    except (OSError, ValueError, KeyError, csv.Error) as error:
        print(f"Benchmark evaluation failed: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
