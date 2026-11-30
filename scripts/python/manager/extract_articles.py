# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║██╔██╗ ██║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔██╗ ██║██║   ██║██║╚██╗██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚══╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : extract_articles.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Monday November 30 2026
#
# ===========================================================================
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable, Iterator

import pyarrow.parquet as pq


SPLITS = ("train", "validation", "test")
BATCH_SIZE = 8192
ARTICLE_TITLE = re.compile(r"^=\s+(?!\=)(.+?)\s+=$")
TEXT_WORD = re.compile(r"[^\W_]+", re.UNICODE)
NUMERIC_RANGE_START = re.compile(r"^\s*\d+(?:\s*@-@\s*|\s*[–—-]\s*)\d+\b")
TRAILING_SEPARATOR = re.compile(r"[,;:]\s*$")
LEADING_STOP_WORDS = {"a", "an", "the", "in", "on", "at"}


def textRows(files: list[Path]) -> Iterator[str]:
    for file in files:
        parquet = pq.ParquetFile(file)
        if "text" not in parquet.schema_arrow.names:
            raise SystemExit(f"Missing 'text' column in {file}")

        for batch in parquet.iter_batches(batch_size=BATCH_SIZE, columns=["text"]):
            for value in batch.column(0).to_pylist():
                yield value or ""


def articleTitle(line: str) -> str | None:
    match = ARTICLE_TITLE.fullmatch(line.strip())
    return match.group(1).strip() if match else None


def textWords(text: str) -> list[str]:
    return [word.casefold() for word in TEXT_WORD.findall(text)]


def wordsMatch(left: str, right: str) -> bool:
    return left == right or (min(len(left), len(right)) >= 4 and (left.startswith(right) or right.startswith(left)))


def titleMatch(title: str, opening: str) -> bool:
    title_words = list(dict.fromkeys(textWords(title)))
    opening_words = textWords(opening)[:max(20, len(title_words) * 2)]
    matching_words = [word for word in title_words if any(wordsMatch(word, opening_word) for opening_word in opening_words)]
    score = len(matching_words) / max(len(title_words), 1)
    title_phrase = " ".join(title_words)
    opening_phrase = " ".join(opening_words)
    phrase_match = title_phrase in opening_phrase
    first_content_word = next((word for word in opening_words if word not in LEADING_STOP_WORDS), "")
    lead_match = any(wordsMatch(first_content_word, word) for word in title_words)
    return phrase_match or score >= 0.5 or lead_match


def inlineBoundaryRows(rows: Iterable[str]) -> set[int]:
    accepted_rows = set()
    pending_candidate = None
    previous_line = ""
    row_number = 0

    for line in rows:
        row_number += 1
        if pending_candidate is not None and line.strip():
            candidate_row, title, previous = pending_candidate
            title_supported = titleMatch(title, line)
            previous_complete = bool(re.search(r"[.!?][\"'”’)]?\s*$", previous.strip()))
            opening_words = textWords(line)
            opening_is_prose = len(opening_words) >= 12 and line.rstrip().endswith((".", "!", "?"))
            structured = "=" in line or NUMERIC_RANGE_START.match(line) is not None
            if title_supported and previous_complete and opening_is_prose and not structured:
                accepted_rows.add(candidate_row)
            pending_candidate = None

        title = articleTitle(line)
        if title is not None and previous_line.strip():
            pending_candidate = (row_number, title, previous_line)

        previous_line = line

    return accepted_rows


def iterArticles(rows: Iterable[str], inline_boundary_rows: set[int] | None = None) -> Iterator[tuple[int, int, int, str, str]]:
    current_title = None
    current_rows = []
    current_start_row = 1
    current_title_row = 1
    preamble_rows = []
    pending_title = None
    pending_row = 0
    pending_rows = []
    previous_line = ""
    row_number = 0
    inline_boundary_rows = inline_boundary_rows or set()

    for line in rows:
        row_number += 1
        candidate = articleTitle(line)

        if pending_title is not None:
            if not line.strip():
                pending_rows.append((row_number, line))
                previous_line = line
                continue

            title_supported = titleMatch(pending_title, line)
            short_fragment = len(textWords(line)) < 5 and TRAILING_SEPARATOR.search(pending_title) is not None
            table_like = "=" in line or NUMERIC_RANGE_START.match(line) is not None or short_fragment
            accepted = title_supported or not table_like

            if accepted:
                if current_title is not None:
                    yield current_start_row, pending_row - 1, current_title_row, current_title, "".join(current_rows)
                current_title = pending_title
                current_title_row = pending_row
                current_start_row = 1 if not current_rows and preamble_rows else pending_row
                current_rows = [text for _, text in preamble_rows + pending_rows]
                preamble_rows = []
            elif current_title is None:
                preamble_rows.extend(pending_rows)
            else:
                current_rows.extend(text for _, text in pending_rows)

            pending_title = None
            pending_rows = []

        if candidate is not None and (row_number == 1 or not previous_line.strip() or row_number in inline_boundary_rows):
            pending_title = candidate
            pending_row = row_number
            pending_rows = [(row_number, line)]
        elif current_title is None:
            preamble_rows.append((row_number, line))
        else:
            current_rows.append(line)

        previous_line = line

    if pending_title is not None:
        if current_title is None:
            preamble_rows.extend(pending_rows)
        else:
            current_rows.extend(text for _, text in pending_rows)

    if current_title is not None:
        if preamble_rows:
            current_rows = [text for _, text in preamble_rows] + current_rows
            current_start_row = preamble_rows[0][0]
        yield current_start_row, row_number, current_title_row, current_title, "".join(current_rows)
    elif preamble_rows:
        raise SystemExit("No article boundary could be confirmed; source text was not written.")


def extractSplit(split: str, files: list[Path], output_dir: Path) -> int:
    output_path = output_dir / f"{split}.jsonl"
    article_count = 0
    covered_source_rows = 0
    expected_start_row = 1
    source_row_count = 0
    inline_boundary_rows = inlineBoundaryRows(textRows(files))

    with output_path.open("w", encoding="utf-8") as output:
        articles = iterArticles(textRows(files), inline_boundary_rows)
        for start_row, end_row, title_row, title, text in articles:
            if start_row != expected_start_row:
                raise SystemExit(f"Source row gap or overlap in {split}: expected row {expected_start_row}, got {start_row}")
            article_count += 1
            source_row_count = end_row
            covered_source_rows += end_row - start_row + 1
            record = {
                "id": f"{split}-{article_count:06d}",
                "split": split,
                "source_row_start": start_row,
                "source_row_end": end_row,
                "title_row": title_row,
                "title": title,
                "text": text,
            }
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            expected_start_row = end_row + 1

    if covered_source_rows != source_row_count or expected_start_row != source_row_count + 1:
        raise SystemExit(f"Source text was not fully covered during extraction of {split}.")

    return article_count


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract WikiText articles from raw Parquet rows into JSONL.")
    parser.add_argument("--dataset-dir", type=Path, default=Path("data/wikitext-103-raw/wikitext-103-raw-v1"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/interim/wikitext-103-raw"))
    args = parser.parse_args()

    files_by_split = {split: sorted(args.dataset_dir.glob(f"{split}-*.parquet")) for split in SPLITS}
    missing_splits = [split for split, files in files_by_split.items() if not files]
    if missing_splits:
        raise SystemExit(f"No Parquet files found for {', '.join(missing_splits)} in {args.dataset_dir}")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    for split, files in files_by_split.items():
        article_count = extractSplit(split, files, args.output_dir)
        print(f"{split}: {article_count} articles -> {args.output_dir / f'{split}.jsonl'}")


if __name__ == "__main__":
    main()
