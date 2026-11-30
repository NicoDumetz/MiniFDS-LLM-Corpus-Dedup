# MiniFDS: LLM Corpus Deduplication

MiniFDS is a project to explore distributed storage and duplicate detection for large text corpora. The initial project work will focus on building a small distributed file storage prototype and evaluating corpus deduplication workflows.

The repository is at an early setup stage. The current code includes scripts for downloading and auditing WikiText-103, and extracting provisional article records from its raw Parquet files. Storage, deduplication, and evaluation components will be added as the project develops.

## Dataset

The downloader fetches the WikiText-103 Parquet files from the [`Salesforce/wikitext`](https://huggingface.co/datasets/Salesforce/wikitext) dataset on Hugging Face, pinned to revision `b08601e04326c79dfdd32d625aee71d232d685c3` for reproducibility.

Install the Python dependencies from the repository root:

```bash
python3 -m pip install -r requirement.txt
```

Install dependencies once before running the workflows. The shell scripts do not install packages. They can be called from any working directory and find the repository root from their own location.

Prepare or reuse the dataset and extract provisional articles:

```bash
bash scripts/download_dataset.sh
```

This runs `download_dataset.py` followed by `extract_articles.py`. The downloader prefers the raw WikiText-103 subset and saves it to `data/wikitext-103-raw/`; if all four expected Parquet files are already present, it skips downloading. Extraction writes only the article data to `data/interim/wikitext-103-raw/{train,validation,test}.jsonl`. The raw Parquet files remain in place. For a custom destination, run the Python downloader directly:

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

Run the extraction tests with:

```bash
python3 -m unittest discover -s tests -v
```

## Exact article duplicates

Audit exact duplicates across the extracted article JSONL files with:

```bash
python3 scripts/python/audit/audit_exact_duplicates.py
```

The script compares complete article text after collapsing consecutive whitespace, lists duplicate groups within train and overlaps between each pair of splits, and writes article IDs and titles for every match to `results/audit/exact_duplicate_audit.json`. It does not modify or remove articles. Counts describe the provisional extraction, currently 28,474 train articles. Use `--input-dir` or `--output` to change the paths.

## Project status

This repository currently contains project scaffolding and scripts for dataset download, audit, and article extraction. More documentation will be added as the implementation and evaluation plan take shape.
