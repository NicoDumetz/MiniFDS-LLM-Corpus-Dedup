// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluator.hpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#pragma once
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "MinHashEvaluatorTypes.hpp"

namespace MINHASH { class MinHash; }
namespace MINHASH { class MinHashEvaluatorInput; }
namespace MINHASH { class MinHashEvaluatorOutput; }

namespace MINHASH {

	class MinHashEvaluator {
	public:
		static int run(int argc, char *argv[]);

	private:
		friend class MinHashEvaluatorInput;
		friend class MinHashEvaluatorOutput;

	private:
		using Options = MinHashEvaluatorOptions;
		using Document = MinHashEvaluatorDocument;
		using PairScore = MinHashEvaluatorPairScore;
		using Durations = MinHashEvaluatorDurations;
		using DocumentList = std::vector<Document>;
		using SeenIds = std::unordered_set<std::string>;
		using PairScores = std::vector<PairScore>;
		using ArgumentHandler = void (*)(int &, int, char **, Options &);

	private:
		static bool parseArguments(int argc, char *argv[], Options &options);
		static std::string nextArgumentValue(int &index, int argc, char **argv, const std::string &option);
		static std::uint64_t parseUnsignedValue(int &index, int argc, char **argv, const std::string &option);
		static void setInputDir(int &index, int argc, char **argv, Options &options) { options.input_dir = nextArgumentValue(index, argc, argv, "--input-dir"); }
		static void setOutputDir(int &index, int argc, char **argv, Options &options) { options.output_dir = nextArgumentValue(index, argc, argv, "--output-dir"); }
		static void setSignatureSize(int &index, int argc, char **argv, Options &options);
		static void setSeed(int &index, int argc, char **argv, Options &options) { options.seed = parseUnsignedValue(index, argc, argv, "--seed"); }
		static void setMethod(int &index, int argc, char **argv, Options &options);
		static void requestHelp(int &, int, char **, Options &options) { options.help_requested = true; }
		static void computeShingles(DocumentList &documents);
		static PairScores comparePairs(const DocumentList &documents, const MINHASH::MinHash &minhash);
		static PairScores comparePairsExact(const DocumentList &documents);
		static void computeScores(const Options &options, DocumentList &documents, PairScores &pairs, Durations &durations);
		static void writeOutputs(const Options &options, const PairScores &pairs, Durations &durations, std::chrono::steady_clock::time_point total_start);
		static double secondsSince(std::chrono::steady_clock::time_point start) { return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count(); }

	private:
		inline static constexpr std::size_t SHINGLE_SIZE = 5;
		inline static const std::unordered_map<std::string, ArgumentHandler> ARGUMENT_HANDLERS = {
			{"--input-dir", setInputDir},
			{"--output-dir", setOutputDir},
			{"--signature-size", setSignatureSize},
			{"--seed", setSeed},
			{"--method", setMethod},
			{"--help", requestHelp},
			{"-h", requestHelp}
		};
	};

}
