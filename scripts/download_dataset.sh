#!/usr/bin/env bash
# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : download_dataset.sh
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Tuesday December 01 2026
#
# ===========================================================================

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
BENCHMARK_DIR="${PROJECT_ROOT}/data/processed/near_duplicate_benchmark"
cd "$PROJECT_ROOT"

python3 scripts/python/download/download_dataset.py
python3 scripts/python/manager/extract_articles.py

python3 scripts/python/benchmark/dataset/rebuild_benchmark_dataset.py --split development --destination "$BENCHMARK_DIR"
python3 scripts/python/benchmark/dataset/rebuild_benchmark_dataset.py --split test --destination "$BENCHMARK_DIR"

python3 scripts/python/benchmark/dataset/validate_benchmark.py --input-dir "$BENCHMARK_DIR/development" --results-dir results/benchmark/development
python3 scripts/python/benchmark/dataset/validate_benchmark.py --input-dir "$BENCHMARK_DIR/test" --results-dir results/benchmark/test
