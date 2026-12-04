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
# File        : benchmark.sh
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
SPLIT="development"
SIGNATURE_SIZE=128
SEED=42
REPEATS=1
METHOD="both"
JOBS="${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
VERBOSE=false
NO_COLOR_FLAG=false
TEMP_DIR=""

usage() {
    cat <<'EOF'
Usage: scripts/benchmark.sh [options]
  --split development       Evaluate the frozen development split (default; final test is reserved).
  --signature-size N        MinHash signature size (default: 128).
  --seed N                  Random seed (default: 42).
  --repeats N               Fresh-process repetitions (default: 1).
  --method exact|minhash|both  Evaluation path (default: both).
  --jobs N                  Parallel build jobs (default: CMAKE_BUILD_PARALLEL_LEVEL or 2).
  --verbose                 Show full configure and build output.
  --no-color                Disable colored status headings.
  --help                    Show this help.
EOF
}

fail_usage() {
    printf 'Error: %s\n' "$1" >&2
    usage >&2
    exit 2
}

while (($#)); do
    case "$1" in
        --split) (($# >= 2)) || fail_usage "--split requires a value."; SPLIT="$2"; shift 2 ;;
        --signature-size) (($# >= 2)) || fail_usage "--signature-size requires a positive integer."; SIGNATURE_SIZE="$2"; shift 2 ;;
        --seed) (($# >= 2)) || fail_usage "--seed requires a non-negative integer."; SEED="$2"; shift 2 ;;
        --repeats) (($# >= 2)) || fail_usage "--repeats requires a positive integer."; REPEATS="$2"; shift 2 ;;
        --method) (($# >= 2)) || fail_usage "--method requires exact, minhash or both."; METHOD="$2"; shift 2 ;;
        --jobs) (($# >= 2)) || fail_usage "--jobs requires a positive integer."; JOBS="$2"; shift 2 ;;
        --verbose) VERBOSE=true; shift ;;
        --no-color) NO_COLOR_FLAG=true; shift ;;
        --help|-h) usage; exit 0 ;;
        *) fail_usage "Unknown option '$1'." ;;
    esac
done

[[ "$SPLIT" == development ]] || fail_usage "Only development can be evaluated; the final test split is reserved."
[[ "$SIGNATURE_SIZE" =~ ^[1-9][0-9]*$ ]] || fail_usage "--signature-size must be a positive integer."
[[ "$SEED" =~ ^(0|[1-9][0-9]*)$ ]] || fail_usage "--seed must be a non-negative integer."
[[ "$REPEATS" =~ ^[1-9][0-9]*$ ]] || fail_usage "--repeats must be a positive integer."
[[ "$METHOD" == exact || "$METHOD" == minhash || "$METHOD" == both ]] || fail_usage "--method must be exact, minhash or both."
[[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || fail_usage "--jobs and CMAKE_BUILD_PARALLEL_LEVEL must be positive integers."

if [[ -t 1 && -z "${NO_COLOR:-}" && "$NO_COLOR_FLAG" == false ]]; then
    COLOR_CYAN=$'\033[36m'; COLOR_GREEN=$'\033[32m'; COLOR_RED=$'\033[31m'; COLOR_RESET=$'\033[0m'
else
    COLOR_CYAN=""; COLOR_GREEN=""; COLOR_RED=""; COLOR_RESET=""
fi

print_status() { printf '%s[%s]%s %s\n' "$1" "$2" "$COLOR_RESET" "$3"; }
run_command() {
    if [[ "$VERBOSE" == true ]]; then printf '+'; printf ' %q' "$@"; printf '\n'; "$@"; else "$@" >/dev/null; fi
}
finish() {
    local status=$?
    if [[ -n "$TEMP_DIR" && -d "$TEMP_DIR" ]]; then rm -rf -- "$TEMP_DIR"; fi
    if ((status != 0)); then print_status "$COLOR_RED" FAIL "Benchmark stopped with exit code ${status}."; fi
}
trap finish EXIT

INPUT_DIR="${PROJECT_ROOT}/data/processed/near_duplicate_benchmark/development"
REFERENCE="${PROJECT_ROOT}/results/benchmark/development/all_pair_scores.csv"
[[ -d "$INPUT_DIR" ]] || fail_usage "Development benchmark directory is missing: ${INPUT_DIR}"
[[ -f "$REFERENCE" ]] || fail_usage "Frozen exact-reference CSV is missing: ${REFERENCE}"

BUILD_DIR="${PROJECT_ROOT}/build/benchmark-release"
print_status "$COLOR_CYAN" BUILD "Configuring dedicated Release evaluator build."
run_command cmake -S "$PROJECT_ROOT" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DBUILD_MINHASH_EVALUATOR=ON
print_status "$COLOR_CYAN" BUILD "Building evaluate_minhash with ${JOBS} jobs."
run_command cmake --build "$BUILD_DIR" --target evaluate_minhash --parallel "$JOBS"

TEMP_DIR="$(mktemp -d "/tmp/minifds-benchmark.XXXXXX")"
MINHASH_REFERENCE=""
EXACT_REFERENCE=""
MINHASH_TIMINGS=()
EXACT_TIMINGS=()
for ((repetition = 1; repetition <= REPEATS; ++repetition)); do
    repetition_dir="${TEMP_DIR}/repetition-${repetition}"
    mkdir -p "$repetition_dir"
    if [[ "$METHOD" == both ]]; then
        if ((repetition % 2 == 1)); then METHODS=(exact minhash); else METHODS=(minhash exact); fi
    else
        METHODS=("$METHOD")
    fi
    for method in "${METHODS[@]}"; do
        method_dir="${repetition_dir}/${method}"
        mkdir "$method_dir"
        print_status "$COLOR_CYAN" RUN "Fresh ${method} process, repetition ${repetition}/${REPEATS}: signature ${SIGNATURE_SIZE}, seed ${SEED}."
        "$BUILD_DIR/evaluate_minhash" --method "$method" --input-dir "$INPUT_DIR" --output-dir "$method_dir" --signature-size "$SIGNATURE_SIZE" --seed "$SEED"
        if [[ "$method" == exact ]]; then
            pair_file="${method_dir}/exact_pairs.csv"
            if [[ -z "$EXACT_REFERENCE" ]]; then EXACT_REFERENCE="$pair_file"; elif ! cmp -s "$EXACT_REFERENCE" "$pair_file"; then printf 'Repeated exact runs produced different pair CSVs.\n' >&2; exit 1; fi
            EXACT_TIMINGS+=("${method_dir}/timings.csv")
        else
            pair_file="${method_dir}/estimated_pairs.csv"
            if [[ -z "$MINHASH_REFERENCE" ]]; then MINHASH_REFERENCE="$pair_file"; elif ! cmp -s "$MINHASH_REFERENCE" "$pair_file"; then printf 'Repeated MinHash runs produced different pair CSVs.\n' >&2; exit 1; fi
            MINHASH_TIMINGS+=("${method_dir}/timings.csv")
        fi
    done
done

print_status "$COLOR_CYAN" EVALUATE "Verifying pair sets and exact scores against the frozen Python reference."
EVALUATOR="${PROJECT_ROOT}/benchmark/minhash/python/evaluate_minhash_results.py"
EVALUATION_ARGS=(
    --input-dir "$INPUT_DIR" --reference "$REFERENCE" --method "$METHOD"
    --signature-size "$SIGNATURE_SIZE" --seed "$SEED" --repeats "$REPEATS"
)
if [[ "$METHOD" == minhash || "$METHOD" == both ]]; then EVALUATION_ARGS+=(--pairs "$MINHASH_REFERENCE" --timing-files "${MINHASH_TIMINGS[@]}"); fi
if [[ "$METHOD" == exact || "$METHOD" == both ]]; then EVALUATION_ARGS+=(--exact-pairs "$EXACT_REFERENCE" --exact-timing-files "${EXACT_TIMINGS[@]}"); fi
python3 "$EVALUATOR" "${EVALUATION_ARGS[@]}"
print_status "$COLOR_GREEN" PASS "Development evaluation completed. Temporary files were removed."
