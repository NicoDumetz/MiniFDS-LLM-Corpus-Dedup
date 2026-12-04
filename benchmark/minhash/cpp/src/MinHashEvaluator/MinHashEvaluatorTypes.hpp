// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluator.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#pragma once
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <string>
#include <unordered_set>
#include <vector>

namespace MINHASH {

	struct MinHashEvaluatorOptions {
		std::filesystem::path input_dir;
		std::filesystem::path output_dir;
		std::size_t signature_size = 128;
		std::uint64_t seed = 42;
		std::string method = "minhash";
		bool help_requested = false;
	};

	struct MinHashEvaluatorDocument {
		std::string id;
		std::string text;
		std::unordered_set<std::string> shingles;
		std::vector<std::uint64_t> signature;
	};

	struct MinHashEvaluatorPairScore {
		std::string left_id;
		std::string right_id;
		double estimate = 0.0;
	};

	struct MinHashEvaluatorDurations {
		double input_loading = 0.0;
		double shared_preprocessing = 0.0;
		double exact_pair_comparison = 0.0;
		double minhash_signature_construction = 0.0;
		double minhash_pair_comparison = 0.0;
		double output_writing = 0.0;
		double total_runtime = 0.0;
		double total_exact_computation = 0.0;
		double total_minhash_computation = 0.0;
	};

}
