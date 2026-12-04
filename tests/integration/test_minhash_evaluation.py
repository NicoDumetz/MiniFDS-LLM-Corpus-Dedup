# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : test_minhash_evaluation.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


EXECUTABLE = Path(sys.argv.pop(1)).resolve()


class MinHashExecutableTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.input_dir = self.root / "input"
        (self.input_dir / "variants").mkdir(parents=True)
        self.output_dir = self.root / "output"
        sources = [self.source("s1", "alpha beta gamma delta epsilon zeta"), self.source("s2", "one two three four five six")]
        distractors = [self.source("d1", "red blue green yellow orange purple", "distractor")]
        self.writeJsonLines(self.input_dir / "sources.jsonl", sources)
        self.writeJsonLines(self.input_dir / "distractors.jsonl", distractors)
        manifest = {
            "split": "fixture",
            "roles": {
                "sources": [record["id"] for record in sources],
                "distractors": [record["id"] for record in distractors],
            },
        }
        (self.input_dir / "selection_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        for source in sources:
            for variant_type in ("A", "B", "C", "D"):
                path = self.input_dir / "variants" / f"{source['id']}_{variant_type}.json"
                variant = {"source_id": source["id"], "variant_type": variant_type, "text": source["text"] + " extra words"}
                path.write_text(json.dumps(variant), encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    @staticmethod
    def source(document_id, text, role="source"):
        return {
            "id": document_id, "split": "development", "role": role, "title": document_id,
            "text": text, "token_count": len(text.split()), "length_category": "fixture",
        }

    @staticmethod
    def writeJsonLines(path, records):
        path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")

    def invoke(self, input_dir=None, output_dir=None, method="minhash"):
        command = [
            str(EXECUTABLE), "--input-dir", str(input_dir or self.input_dir),
            "--output-dir", str(output_dir or self.output_dir), "--signature-size", "16", "--seed", "42", "--method", method,
        ]
        return subprocess.run(command, text=True, capture_output=True)

    def test_expected_ids_all_pairs_and_deterministic_outputs(self):
        first = self.invoke()
        self.assertEqual(first.returncode, 0, first.stderr)
        first_csv = (self.output_dir / "estimated_pairs.csv").read_bytes()
        with (self.output_dir / "estimated_pairs.csv").open(newline="", encoding="utf-8") as result_file:
            rows = list(csv.DictReader(result_file))
        self.assertEqual(len(rows), 55)
        self.assertEqual(rows[0]["left_id"], "distractor:d1")
        all_pair_ids = {row["left_id"] for row in rows} | {row["right_id"] for row in rows}
        expected_variants = {
            f"variant:{source_id}_{variant_type}"
            for source_id in ("s1", "s2")
            for variant_type in ("A", "B", "C", "D")
        }
        expected_ids = {"distractor:d1", "source:s1", "source:s2"} | expected_variants
        self.assertEqual(all_pair_ids, expected_ids)
        second_dir = self.root / "second-output"
        second = self.invoke(output_dir=second_dir)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(first_csv, (second_dir / "estimated_pairs.csv").read_bytes())
        with (self.output_dir / "timings.csv").open(encoding="utf-8", newline="") as timing_file:
            self.assertEqual(len(list(csv.DictReader(timing_file))), 9)

    def test_exact_method_writes_all_known_pair_scores(self):
        result = self.invoke(method="exact")
        self.assertEqual(result.returncode, 0, result.stderr)
        with (self.output_dir / "exact_pairs.csv").open(newline="", encoding="utf-8") as pair_file:
            rows = list(csv.DictReader(pair_file))
        self.assertEqual(len(rows), 55)
        matching_pair = next(row for row in rows if {row["left_id"], row["right_id"]} == {"source:s1", "variant:s1_A"})
        self.assertAlmostEqual(float(matching_pair["exact_jaccard"]), 0.5)

    def test_duplicate_document_ids_fail(self):
        self.writeJsonLines(self.input_dir / "sources.jsonl", [self.source("s1", "a b c d e f"), self.source("s1", "one two three four five")])
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("duplicate document identifier", result.stderr)

    def test_missing_variant_fails(self):
        (self.input_dir / "variants" / "s2_D.json").unlink()
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required variant file is missing", result.stderr)

    def test_malformed_jsonl_fails(self):
        (self.input_dir / "sources.jsonl").write_text("{not json}\n", encoding="utf-8")
        result = self.invoke()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid JSON", result.stderr)


if __name__ == "__main__":
    unittest.main()
