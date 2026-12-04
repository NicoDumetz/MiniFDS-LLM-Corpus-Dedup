# MiniFDS: LLM Corpus Deduplication

MiniFDS is a project to explore distributed storage and duplicate detection for large text corpora. The initial project work will focus on building a small distributed file storage prototype and evaluating corpus deduplication workflows.

## C++ build and tests

Install the system dependencies on Fedora:

```bash
sudo dnf install cmake gcc-c++ libicu-devel json-devel python3 git
```

CMake discovers production `.cpp`, `.hpp` and `.h` files under `src/`. Build production with `./scripts/build.sh`, or run the maintainable CTest suite with:

```bash
./scripts/test.sh
```

Catch2 v3.7.1 is fetched at the first test configuration and kept separate from the production library. Configuration needs network access to fetch that pinned dependency. The project also needs CMake 3.26 or newer, a C++17 compiler, ICU (`uc` and `i18n`), nlohmann-json 3.11, Python 3 for the preprocessing reference check and metrics, and Git for the initial Catch2 fetch. No packages are installed automatically by the scripts.

Select categories, apply a CTest regular expression, or enable AddressSanitizer and UndefinedBehaviorSanitizer with:

```bash
./scripts/test.sh --unit
./scripts/test.sh --unit --functional
./scripts/test.sh --filter 'minhash|signature'
./scripts/test.sh --build-type Release
./scripts/test.sh --sanitize
./scripts/test.sh --list --integration
```

The runner supports `--jobs N`, `--verbose`, `--no-color` and `--help`. It can be called from any working directory. CTest labels tests by category and emits a JUnit report and its normal logs in the selected ignored build directory. LeakSanitizer is disabled for compatibility with environments that run child processes under ptrace.

To add a Catch2 test, create a `test_*.cpp` under `tests/unit/`, `tests/functional/` or `tests/integration/`, include `<catch2/catch_test_macros.hpp>`, and add descriptive `TEST_CASE`/`SECTION` blocks. For example:

```cpp
#include <catch2/catch_test_macros.hpp>

TEST_CASE("A simple correctness check", "[unit]")
{
    REQUIRE(2 + 2 == 4);
}
```

No runner, workflow or registration changes are needed; the shell command reconfigures CMake and discovers new files automatically. `tests/fixtures/` holds small inputs. The integration test compares the C++ token sequence and five-token textual shingle set against Python's NFC, casefold and whitespace-split reference.

Correctness tests are separate from benchmark evaluation. The test workflow never downloads WikiText, generates benchmark variants or runs the final benchmark.

## MinHash development evaluation

The MinHash evaluation files are grouped under `benchmark/minhash/`. C++ has a small `main.cpp` and separate source folders for the evaluator, input loader and output writer; Python has its own sibling directory. Dataset selection, reconstruction and validation scripts are grouped in `scripts/python/benchmark/dataset/`.

Compare exact Jaccard and MinHash on the frozen development split with the default 128-value signature and seed 42:

```bash
./scripts/benchmark.sh
```

The runner also accepts explicit configuration and repeated fresh-process runs:

```bash
./scripts/benchmark.sh --split development --signature-size 128 --seed 42
./scripts/benchmark.sh --repeats 3
./scripts/benchmark.sh --method exact --repeats 3
./scripts/benchmark.sh --method minhash --repeats 3
./scripts/benchmark.sh --method both --repeats 3
./scripts/benchmark.sh --jobs 4
./scripts/benchmark.sh --verbose --no-color
```

The final test split is reserved and the runner rejects any other split. The executable reads only development sources, distractors and expected variant files. It checks the 30 sources, 50 distractors, 120 variants, 200 documents and 19,900 unordered pairs. Pair outputs are temporary, compared across repetitions, checked by canonical IDs, then deleted. Nothing from this evaluation is written under `results/`.

The terminal summary includes MinHash error over all pairs and reference-positive pairs at thresholds 0.70, 0.80 and 0.90, plus TP, FP, TN, FN, precision, recall and F1. Undefined classification metrics are printed as `null`.

Exact Jaccard iterates over the smaller complete textual five-token shingle set, probes membership in the larger set and calculates union size from set sizes; it creates no temporary intersection or union. All 19,900 exact scores are checked by canonical document IDs against the frozen Python reference with a tolerance of `1e-12`. The MinHash path continues to report direct thresholding metrics, not LSH candidate recall or results after exact verification. The program compares every pair; it does not implement LSH, Spark or MiniDFS.

Timing uses `steady_clock`. Both paths use the same tokenizer and shingler. Exact computation is shared preprocessing plus exact pair comparisons; MinHash computation adds signature construction and signature comparisons. The terminal shows median, minimum and maximum, with loading and CSV writing separate. Two ratios compare exact/MinHash pair comparison and total computation; a ratio below 1 means MinHash is slower. Temporary pair and timing CSVs live under `/tmp` and are removed when the script exits. Compilation and Python validation are outside computation timings.

The project includes WikiText-103 download, extraction and audit workflows, a C++ text preprocessing and MinHash prototype, and a reproducible development-split evaluation pipeline. Distributed storage and MiniDFS components remain future work.

## Dataset

The downloader fetches the WikiText-103 Parquet files from the [`Salesforce/wikitext`](https://huggingface.co/datasets/Salesforce/wikitext) dataset on Hugging Face, pinned to revision `b08601e04326c79dfdd32d625aee71d232d685c3` for reproducibility.

Install the Python dependencies from the repository root:

```bash
python3 -m pip install -r requirement.txt
```

Install dependencies once before running the workflows. The shell scripts do not install packages. They can be called from any working directory and find the repository root from their own location.

Prepare the dataset, restore both benchmark splits, and regenerate their results:

```bash
bash scripts/download_dataset.sh
```

This downloads or reuses the pinned Parquet files, extracts the three article JSONL files, reconstructs the saved development and test benchmarks, and runs their exact validators. The downloader prefers the raw WikiText-103 subset and saves it to `data/wikitext-103-raw/`; if all four expected Parquet files are already present, it skips downloading. Extraction writes the articles to `data/interim/wikitext-103-raw/{train,validation,test}.jsonl`. Reconstruction restores the original sources, distractors, variants and selection/generation manifests under `data/processed/near_duplicate_benchmark/`. Validation regenerates the score CSVs and reports under `results/benchmark/{development,test}/`. The raw Parquet files remain in place. For a custom destination, run the Python downloader directly:

```bash
python3 scripts/python/download/download_dataset.py data/wikitext-103-raw
```

The downloaded dataset is excluded from version control.

Audit the raw Parquet data and prepared article JSONL files:

```bash
bash scripts/audit_dataset.sh
```

This runs `audit_dataset.py` and then `audit_exact_duplicates.py`, producing `results/audit/dataset_audit.json` and `results/audit/exact_duplicate_audit.json`. The scripts only read the Parquet and JSONL inputs; their outputs are organized under `results/audit/`.

## Dataset audit

Run the audit from the repository root:

```bash
python3 scripts/python/audit/audit_dataset.py
```

By default, it reads the raw WikiText-103 Parquet files from `data/wikitext-103-raw/wikitext-103-raw-v1/` and writes its JSON output to `results/audit/dataset_audit.json`. Pass `--dataset-dir` or `--output` to change either path. The output contains split sizes, empty records, exact duplicate counts, candidate heading counts, and exact row overlaps between splits.

## Article extraction

Extract provisional articles from the raw dataset with:

```bash
python3 scripts/python/manager/extract_articles.py
```

By default, this writes one JSONL file per split under `data/interim/wikitext-103-raw/`. Single-equals title candidates are checked against the surrounding text. Candidates without a preceding blank row start an article only when the opening supports the title, reads as prose, and the previous row ends a sentence. Each JSONL record keeps its source text and source row range, and the script checks that source rows are covered without gaps or overlaps. Use `--dataset-dir` or `--output-dir` to change the paths.

Run the C++ unit, functional and preprocessing reference tests with `./scripts/test.sh` as described above.

## Exact article duplicates

Audit exact duplicates across the extracted article JSONL files with:

```bash
python3 scripts/python/audit/audit_exact_duplicates.py
```

The script compares complete article text after collapsing consecutive whitespace, lists duplicate groups within train and overlaps between each pair of splits, and writes article IDs and titles for every match to `results/audit/exact_duplicate_audit.json`. It does not modify or remove articles. Counts describe the provisional extraction, currently 28,474 train articles. Use `--input-dir` or `--output` to change the paths.

## Near-duplicate articles

Run the near-duplicate analysis with:

```bash
python3 scripts/python/audit/near_duplicates/audit_near_duplicates.py
```

It uses a 256-item bottom-k shingle sketch to limit memory, stores full shingle sets temporarily on disk, and computes Jaccard similarity exactly for candidate pairs. Candidate discovery and per-threshold counts are approximate because pairs not found by the sketch are not checked. The JSON output and matching-pair JSONL are saved under `results/audit/`. Use `--input`, `--output`, or `--thresholds` to change the defaults.

Measure candidate recall and precision against exhaustive Jaccard on a deterministic natural sample, plus a separate controlled-variant set:

```bash
python3 scripts/python/audit/near_duplicates/validate_near_duplicates.py
```

The natural sample defaults to 1,000 articles selected by seed `42`; selected IDs are saved with its metrics. For each threshold, recall is the exact pairs found by the sketch divided by all exact pairs; candidate precision is the exact pairs found divided by all sketch-proposed pairs, before exact verification. A threshold with no exact natural pairs has a `null` recall and `not_measurable` status. Natural and synthetic results are written separately to `results/audit/near_duplicate_validation_natural.json` and `results/audit/near_duplicate_validation_synthetic.json`. Use `--sample-size`, `--seed`, `--synthetic-base-count`, or `--thresholds` to adjust the validation.

Select development and final-test source articles and distractors:

```bash
python3 scripts/python/benchmark/dataset/select_benchmark_sources.py
```

The selector uses seed `42` by default. It reads the six reserved pilot articles from the train JSONL and verifies their source-text and normalized-text SHA-256 fingerprints embedded in the selector. It excludes those IDs and every normalized exact copy, then checks exact five-token-shingle Jaccard across the pilot, development and test groups. It does not require the deleted pilot files. The selector writes `sources.jsonl`, `distractors.jsonl` and `selection_manifest.json` under `data/processed/near_duplicate_benchmark/development/` and `test/`. Existing outputs are preserved unless `--overwrite` is passed.

Validate a prepared development or test split after generating its variants:

```bash
python3 scripts/python/benchmark/dataset/validate_benchmark.py \
  --input-dir data/processed/near_duplicate_benchmark/development \
  --results-dir results/benchmark/development
```

Use the corresponding `test` paths to validate the final-test split. The validator checks the manifest, source and distractor JSONL files, and exactly four `A`, `B`, `C` and `D` variant files per source. It writes `validation_report.json`, `source_variant_scores.csv` and `all_pair_scores.csv` to the results directory, including exact Jaccard scores at `0.70`, `0.80` and `0.90`. Distractors are scored as ordinary articles and are never presumed negative. Structural errors still produce the output files, then return a nonzero exit status. Passing validation does not certify factual fidelity or coherence.

Reconstruct either completed split's sources, distractors, variants and manifests from embedded, SHA-256-checked contents:

```bash
python3 scripts/python/benchmark/dataset/rebuild_benchmark_dataset.py \
  --split test \
  --destination /tmp/minifds-reconstruction
```

Use `--split development` for the development files. The script writes the original relative paths under the destination, refuses to overwrite files with different contents, and makes no network or model calls. Complete inputs, variants and manifests for both splits are embedded; the separate selector remains available for creating a new selection.

## Project status

This repository contains scripts for dataset download, audit, article extraction, and controlled near-duplicate benchmark preparation.
