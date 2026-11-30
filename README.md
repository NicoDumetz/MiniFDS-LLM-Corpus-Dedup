# MiniFDS: LLM Corpus Deduplication

MiniFDS is a project to explore distributed storage and duplicate detection for large text corpora. The initial project work will focus on building a small distributed file storage prototype and evaluating corpus deduplication workflows.

The repository is at an early setup stage. The current code includes a script for downloading the WikiText-103 dataset in Parquet format. Storage, deduplication, and evaluation components will be added as the project develops.

## Dataset

The downloader fetches the WikiText-103 Parquet files from the [`Salesforce/wikitext`](https://huggingface.co/datasets/Salesforce/wikitext) dataset on Hugging Face, pinned to revision `b08601e04326c79dfdd32d625aee71d232d685c3` for reproducibility.

Run from the repository root:

```bash
python3 scripts/download_dataset.py
```

The downloader prefers the raw WikiText-103 subset and saves it to `data/wikitext-103-raw/` by default. You can provide a different destination:

```bash
python3 scripts/download_dataset.py data/wikitext-103-raw
```

The script requires Python 3 and installs `huggingface_hub` if it is not already available. The dataset is downloaded locally and is excluded from version control.

## Project status

This repository currently contains project scaffolding and the dataset downloader. More documentation will be added as the implementation and evaluation plan take shape.
