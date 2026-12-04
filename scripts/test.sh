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
# File        : test.sh
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_TYPE="Debug"
FILTER=""
JOBS=""
SANITIZE=false
VERBOSE=false
LIST_ONLY=false
NO_COLOR_FLAG=false
declare -A SELECTED=()

usage() {
    cat <<'EOF'
Usage: scripts/test.sh [options]
  --unit | --functional | --integration  Select categories; combine to select their union.
  --filter PATTERN                      Narrow tests with a CTest regular expression.
  --build-type Debug|Release            Select the CMake build configuration (default: Debug).
  --sanitize                            Enable AddressSanitizer and UndefinedBehaviorSanitizer.
  --jobs N                              Set parallel build jobs (default: CMAKE_BUILD_PARALLEL_LEVEL or 2).
  --verbose                             Show full build and test output.
  --list                                List matching tests without running them.
  --no-color                            Disable colored status headings.
  --help                                Show this help.
EOF
}

fail_usage() {
    printf 'Error: %s\n' "$1" >&2
    usage >&2
    exit 2
}

while (($#)); do
    case "$1" in
        --unit|--functional|--integration) SELECTED["${1#--}"]=1; shift ;;
        --filter) (($# >= 2)) || fail_usage "--filter requires a CTest regular expression."; FILTER="$2"; [[ -n "$FILTER" ]] || fail_usage "--filter cannot be empty."; shift 2 ;;
        --build-type) (($# >= 2)) || fail_usage "--build-type requires Debug or Release."; BUILD_TYPE="$2"; [[ "$BUILD_TYPE" == Debug || "$BUILD_TYPE" == Release ]] || fail_usage "Invalid build type '$BUILD_TYPE'; use Debug or Release."; shift 2 ;;
        --sanitize) SANITIZE=true; shift ;;
        --jobs) (($# >= 2)) || fail_usage "--jobs requires a positive integer."; JOBS="$2"; [[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || fail_usage "Invalid jobs value '$JOBS'; use a positive integer."; shift 2 ;;
        --verbose) VERBOSE=true; shift ;;
        --list) LIST_ONLY=true; shift ;;
        --no-color) NO_COLOR_FLAG=true; shift ;;
        --help|-h) usage; exit 0 ;;
        *) fail_usage "Unknown option '$1'." ;;
    esac
done

if [[ -t 1 && -z "${NO_COLOR:-}" && "$NO_COLOR_FLAG" == false ]]; then
    COLOR_CYAN=$'\033[36m'; COLOR_GREEN=$'\033[32m'; COLOR_RED=$'\033[31m'; COLOR_RESET=$'\033[0m'
else
    COLOR_CYAN=""; COLOR_GREEN=""; COLOR_RED=""; COLOR_RESET=""
fi

CATEGORIES=("${!SELECTED[@]}")
if ((${#CATEGORIES[@]} == 0)); then CATEGORIES=(unit functional integration); fi
IFS='|' read -r -a CATEGORIES_SORTED <<< "$(printf '%s\n' "${CATEGORIES[@]}" | sort | paste -sd'|' -)"
LABEL_REGEX="^($(IFS='|'; printf '%s' "${CATEGORIES_SORTED[*]}"))$"
CONFIG_SUFFIX="$BUILD_TYPE"
if [[ "$SANITIZE" == true ]]; then CONFIG_SUFFIX="${CONFIG_SUFFIX}-sanitize"; fi
BUILD_DIR="${PROJECT_ROOT}/build/tests-${CONFIG_SUFFIX}"
if [[ -z "$JOBS" ]]; then JOBS="${CMAKE_BUILD_PARALLEL_LEVEL:-2}"; fi
[[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || fail_usage "CMAKE_BUILD_PARALLEL_LEVEL must be a positive integer."
if [[ "$SANITIZE" == true ]]; then export ASAN_OPTIONS="${ASAN_OPTIONS:+${ASAN_OPTIONS}:}detect_leaks=0"; fi

print_status() { printf '%s[%s]%s %s\n' "$1" "$2" "$COLOR_RESET" "$3"; }
run_command() {
    if [[ "$VERBOSE" == true ]]; then printf '+'; printf ' %q' "$@"; printf '\n'; "$@"; else "$@" >/dev/null; fi
}
trap 'status=$?; if ((status != 0)); then print_status "$COLOR_RED" FAIL "Pipeline stopped with exit code ${status}."; printf "Summary: %s | %s | failed (exit %s).\n" "${CATEGORIES[*]}" "$BUILD_TYPE" "$status"; fi' EXIT

print_status "$COLOR_CYAN" CONFIGURE "${CATEGORIES[*]} tests | ${BUILD_TYPE} | build: ${BUILD_DIR}"
CONFIGURE_COMMAND=(cmake -S "$PROJECT_ROOT" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE="$BUILD_TYPE" -DBUILD_TESTING=ON -DMINIFDS_ENABLE_SANITIZERS="$SANITIZE" -DFETCHCONTENT_BASE_DIR="$PROJECT_ROOT/build/_deps")
run_command "${CONFIGURE_COMMAND[@]}"
print_status "$COLOR_CYAN" BUILD "Compiling test and production targets (${JOBS} jobs)."
run_command cmake --build "$BUILD_DIR" --parallel "$JOBS"

CTEST_COMMAND=(ctest --test-dir "$BUILD_DIR" --no-tests=error --output-on-failure -L "$LABEL_REGEX")
if [[ -n "$FILTER" ]]; then CTEST_COMMAND+=(-R "$FILTER"); fi
if [[ "$VERBOSE" == true ]]; then CTEST_COMMAND+=(-V); fi
if [[ "$LIST_ONLY" == true ]]; then CTEST_COMMAND+=(--show-only); fi
if [[ "$LIST_ONLY" == false ]]; then CTEST_COMMAND+=(--output-junit "${BUILD_DIR}/test-results.xml"); fi
if [[ "$LIST_ONLY" == true ]]; then
    print_status "$COLOR_CYAN" TEST "Matching tests (not executing)."
else
    print_status "$COLOR_CYAN" TEST "Running selected tests."
fi
if "${CTEST_COMMAND[@]}"; then
    if [[ "$LIST_ONLY" == true ]]; then
        print_status "$COLOR_GREEN" PASS "Listed ${CATEGORIES[*]} tests (${BUILD_TYPE})."
    else
        print_status "$COLOR_GREEN" PASS "${CATEGORIES[*]} tests passed (${BUILD_TYPE})."
    fi
else
    status=$?
    exit "$status"
fi
printf 'Summary: %s | %s%s | passed.\n' "${CATEGORIES[*]}" "$BUILD_TYPE" "$([[ "$SANITIZE" == true ]] && printf ' + sanitizers')"
