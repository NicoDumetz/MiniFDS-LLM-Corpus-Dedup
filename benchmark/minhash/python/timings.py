# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : timings.py
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

from __future__ import annotations
import csv
import math
import statistics
from pathlib import Path

def readTimings(paths: list[Path], method: str) -> list[dict]:
    required = {"input_loading", "shared_preprocessing", "output_writing", "total_runtime"}
    method_phases = {"exact": {"exact_pair_comparison", "total_exact_computation"}, "minhash": {"minhash_signature_construction", "minhash_pair_comparison", "total_minhash_computation"}}
    repetitions = []
    for path in paths:
        phases = {}
        with path.open(encoding="utf-8", newline="") as input_file:
            for row in csv.DictReader(input_file):
                phase = row["phase"]
                seconds = float(row["seconds"])
                if phase in phases or not math.isfinite(seconds) or seconds < 0:
                    raise ValueError(f"{path}: duplicate timing phase or invalid duration")
                phases[phase] = seconds
        if not required.union(method_phases[method]).issubset(phases):
            raise ValueError(f"{path}: required {method} timing phases are missing")
        repetitions.append(phases)
    return repetitions

def timingSummary(repetitions: list[dict], phases: tuple[str, ...]) -> dict:
    return {
        phase: {
            "median": statistics.median(run[phase] for run in repetitions),
            "minimum": min(run[phase] for run in repetitions),
            "maximum": max(run[phase] for run in repetitions),
        }
        for phase in phases
    }

def printTimingTable(method: str, summary: dict) -> None:
    labels = {
        "input_loading": "Loading", "shared_preprocessing": "Shared preprocessing",
        "exact_pair_comparison": "Exact pair comparisons", "minhash_signature_construction": "Signature construction",
        "minhash_pair_comparison": "MinHash pair comparisons", "total_exact_computation": "Exact computation total",
        "total_minhash_computation": "MinHash computation total", "output_writing": "CSV writing",
        "total_runtime": "Executable runtime",
    }
    print(f"\n{method.title()} timings (seconds; median [min, max]):")
    for phase, values in summary.items():
        print(f"  {labels[phase]}: {values['median']:.6f} [{values['minimum']:.6f}, {values['maximum']:.6f}]")
