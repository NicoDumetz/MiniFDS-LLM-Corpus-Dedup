# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_minhash_results.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

import csv
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY_ROOT / "benchmark" / "minhash" / "python"))
import evaluate_minhash_results as evaluator


class MinHashMetricsTests(unittest.TestCase):
    def test_matching_canonical_pairs_ignores_orientation(self):
        with tempfile.TemporaryDirectory() as temporary_dir:
            path = Path(temporary_dir) / "pairs.csv"
            path.write_text("left_id,right_id,jaccard\nb,a,0.5\na,c,0.25\nb,c,1\n", encoding="utf-8")
            result = evaluator.readPairScores(path, {"a", "b", "c"}, "jaccard")
        self.assertEqual(result[("a", "b")], 0.5)
        self.assertEqual(len(result), 3)

    def test_duplicate_and_missing_pairs_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_dir:
            path = Path(temporary_dir) / "pairs.csv"
            path.write_text("left_id,right_id,jaccard\na,b,0.5\nb,a,0.6\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate unordered pair"):
                evaluator.readPairScores(path, {"a", "b", "c"}, "jaccard")

    def test_missing_pair_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_dir:
            path = Path(temporary_dir) / "pairs.csv"
            path.write_text("left_id,right_id,jaccard\na,b,0.5\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing 2 expected pairs"):
                evaluator.readPairScores(path, {"a", "b", "c"}, "jaccard")

    def test_error_and_threshold_metrics_match_manual_example(self):
        reference = {("a", "b"): 0.9, ("a", "c"): 0.8, ("b", "c"): 0.2, ("c", "d"): 0.1}
        estimates = {("a", "b"): 0.8, ("a", "c"): 0.6, ("b", "c"): 0.7, ("c", "d"): 0.1}
        result = evaluator.evaluateMinHash(reference, estimates)
        self.assertAlmostEqual(result["overall_error"]["mae"], 0.2)
        self.assertAlmostEqual(result["overall_error"]["mean_signed_error"], 0.05)
        threshold = result["thresholds"]["0.70"]
        counts = (threshold["tp"], threshold["fp"], threshold["tn"], threshold["fn"])
        self.assertEqual(counts, (1, 1, 1, 1))
        self.assertEqual((threshold["precision"], threshold["recall"], threshold["f1"]), (0.5, 0.5, 0.5))

    def test_undefined_metrics_are_null(self):
        result = evaluator.evaluateMinHash({("a", "b"): 0.9, ("a", "c"): 0.1}, {("a", "b"): 0.1, ("a", "c"): 0.1})
        threshold = result["thresholds"]["0.90"]
        self.assertIsNone(threshold["precision"])
        self.assertEqual(threshold["recall"], 0.0)
        self.assertIsNone(threshold["f1"])
        self.assertIsNone(evaluator.calculateErrorMetrics([])["mae"])

    def test_exact_scores_match_reference_with_configured_tolerance(self):
        reference = {("a", "b"): 1.0, ("a", "c"): 0.25}
        exact = {("a", "b"): 1.0, ("a", "c"): 0.25 + 1e-13}
        result = evaluator.verifyExactScores(exact, reference)
        self.assertAlmostEqual(result, 1e-13)
        with self.assertRaisesRegex(ValueError, "tolerance"):
            evaluator.verifyExactScores({("a", "b"): 1.0, ("a", "c"): 0.251}, reference)


if __name__ == "__main__":
    unittest.main()
