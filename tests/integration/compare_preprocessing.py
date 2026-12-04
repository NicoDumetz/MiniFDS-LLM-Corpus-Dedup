# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : compare_preprocessing.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

import json
import pathlib
import subprocess
import sys
import unicodedata


def reference(text):
    tokens = unicodedata.normalize("NFC", text).casefold().split()
    shingles = {" ".join(tokens[index:index + 5]) for index in range(len(tokens) - 4)}
    return {"tokens": tokens, "shingles": sorted(shingles)}


def main():
    executable = pathlib.Path(sys.argv[1])
    fixture_dir = pathlib.Path(sys.argv[2])
    text = (fixture_dir / "preprocessing.txt").read_text(encoding="utf-8")
    output = subprocess.check_output([str(executable), str(fixture_dir / "preprocessing.txt")], text=True)
    actual = json.loads(output)
    expected = reference(text)
    if actual["tokens"] != expected["tokens"]:
        raise SystemExit(f"Token mismatch; Python Unicode {unicodedata.unidata_version}, ICU Unicode {actual['icu_unicode_version']}")
    if actual["shingles"] != expected["shingles"]:
        raise SystemExit(f"Textual shingle sets differ; Python Unicode {unicodedata.unidata_version}, ICU Unicode {actual['icu_unicode_version']}")
    print(f"C++ tokens and shingles match Python (Python Unicode {unicodedata.unidata_version}, ICU Unicode {actual['icu_unicode_version']}).")


if __name__ == "__main__":
    main()
