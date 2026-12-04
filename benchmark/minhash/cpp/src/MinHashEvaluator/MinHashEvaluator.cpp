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

#include "MinHashEvaluator.hpp"
#include "MinHashEvaluatorInput.hpp"
#include "MinHashEvaluatorOutput.hpp"
#include <algorithm>
#include <charconv>
#include <chrono>
#include <limits>
#include <iostream>
#include <stdexcept>
#include <MinHash/MinHash.hpp>
#include <ExactJaccard/ExactJaccard.hpp>
#include <Shingler/Shingler.hpp>
#include <TextPreprocessor/TextPreprocessor.hpp>

bool MINHASH::MinHashEvaluator::parseArguments(int argc, char *argv[], Options &options)
{
    options.input_dir = "data/processed/near_duplicate_benchmark/development";
    for (int index = 1; index < argc; ++index) {
        const std::string argument = argv[index];
        const auto handler = ARGUMENT_HANDLERS.find(argument);
        if (handler == ARGUMENT_HANDLERS.end())
            throw std::invalid_argument("unknown option: " + argument);
        handler->second(index, argc, argv, options);
        if (options.help_requested) {
            std::cout << "Usage: evaluate_minhash [--input-dir DIR] --output-dir DIR [--method exact|minhash] [--signature-size N] [--seed N]\n";
            return false;
        }
    }
    if (options.output_dir.empty())
        throw std::invalid_argument("--output-dir is required");
    return true;
}

std::string MINHASH::MinHashEvaluator::nextArgumentValue(int &index, int argc, char **argv, const std::string &option)
{
    if (++index >= argc)
        throw std::invalid_argument(option + " requires a value");
    return argv[index];
}

std::uint64_t MINHASH::MinHashEvaluator::parseUnsignedValue(int &index, int argc, char **argv, const std::string &option)
{
    const std::string text = nextArgumentValue(index, argc, argv, option);
    std::uint64_t value = 0;
    const auto result = std::from_chars(text.data(), text.data() + text.size(), value);

    if (result.ec != std::errc{} || result.ptr != text.data() + text.size())
        throw std::invalid_argument(option + " must be a non-negative integer");
    return value;
}

void MINHASH::MinHashEvaluator::setSignatureSize(int &index, int argc, char **argv, Options &options)
{
    const std::uint64_t value = parseUnsignedValue(index, argc, argv, "--signature-size");

    if (value == 0 || value > std::numeric_limits<std::size_t>::max())
        throw std::invalid_argument("--signature-size must be a positive value in range");
    options.signature_size = static_cast<std::size_t>(value);
}

void MINHASH::MinHashEvaluator::setMethod(int &index, int argc, char **argv, Options &options)
{
    options.method = nextArgumentValue(index, argc, argv, "--method");
    if (options.method != "exact" && options.method != "minhash")
        throw std::invalid_argument("--method must be exact or minhash");
}

void MINHASH::MinHashEvaluator::computeShingles(DocumentList &documents)
{
    MINHASH::TextPreprocessor processor;
    MINHASH::Shingler shingler(SHINGLE_SIZE);

    for (Document &document : documents) {
        document.shingles = shingler.build(processor.tokenize(document.text));
        if (document.shingles.empty())
            throw std::runtime_error("document produces no five-token shingles: " + document.id);
    }
}

MINHASH::MinHashEvaluator::PairScores MINHASH::MinHashEvaluator::comparePairs(const DocumentList &documents, const MINHASH::MinHash &minhash)
{
    PairScores pairs;
    const std::size_t pair_count = documents.size() * (documents.size() - 1) / 2;
    double estimate;

    pairs.reserve(pair_count);
    for (std::size_t left = 0; left < documents.size(); ++left) {
        for (std::size_t right = left + 1; right < documents.size(); ++right) {
            estimate = minhash.estimateSimilarity(documents[left].signature, documents[right].signature);
            pairs.push_back(PairScore{documents[left].id, documents[right].id, estimate});
        }
    }
    return pairs;
}

MINHASH::MinHashEvaluator::PairScores MINHASH::MinHashEvaluator::comparePairsExact(const DocumentList &documents)
{
    PairScores pairs;
    const std::size_t pair_count = documents.size() * (documents.size() - 1) / 2;

    pairs.reserve(pair_count);
    for (std::size_t left = 0; left < documents.size(); ++left) {
        for (std::size_t right = left + 1; right < documents.size(); ++right) {
            const double score = MINHASH::ExactJaccard::similarity(documents[left].shingles, documents[right].shingles);
            pairs.push_back(PairScore{documents[left].id, documents[right].id, score});
        }
    }
    return pairs;
}

void MINHASH::MinHashEvaluator::computeScores(const Options &options, DocumentList &documents, PairScores &pairs, Durations &durations)
{
    const auto preprocessing_start = std::chrono::steady_clock::now();

    computeShingles(documents);
    durations.shared_preprocessing = secondsSince(preprocessing_start);
    if (options.method == "exact") {
        const auto comparison_start = std::chrono::steady_clock::now();
        pairs = comparePairsExact(documents);
        durations.exact_pair_comparison = secondsSince(comparison_start);
        durations.total_exact_computation = durations.shared_preprocessing + durations.exact_pair_comparison;
        return;
    }
    const auto signature_start = std::chrono::steady_clock::now();
    MINHASH::MinHash minhash(options.signature_size, options.seed);
    for (Document &document : documents)
        document.signature = minhash.compute(document.shingles);
    durations.minhash_signature_construction = secondsSince(signature_start);
    const auto comparison_start = std::chrono::steady_clock::now();
    pairs = comparePairs(documents, minhash);
    durations.minhash_pair_comparison = secondsSince(comparison_start);
    durations.total_minhash_computation = durations.shared_preprocessing + durations.minhash_signature_construction + durations.minhash_pair_comparison;
}

void MINHASH::MinHashEvaluator::writeOutputs(
    const Options &options, const PairScores &pairs, Durations &durations, std::chrono::steady_clock::time_point total_start)
{
    std::filesystem::create_directories(options.output_dir);
    const auto write_start = std::chrono::steady_clock::now();
    const bool exact = options.method == "exact";

    MinHashEvaluatorOutput::writePairCsv(options.output_dir / (exact ? "exact_pairs.csv" : "estimated_pairs.csv"), pairs, exact ? "exact_jaccard" : "estimated_jaccard");
    durations.output_writing = secondsSince(write_start);
    durations.total_runtime = secondsSince(total_start);
    MinHashEvaluatorOutput::writeTimingsCsv(options.output_dir / "timings.csv", durations);
}

int MINHASH::MinHashEvaluator::run(int argc, char *argv[])
{
    const auto total_start = std::chrono::steady_clock::now();
    Options options;
    Durations durations;
    DocumentList documents;
    PairScores pairs;

    try {
        if (!parseArguments(argc, argv, options))
            return 0;
        const auto input_start = std::chrono::steady_clock::now();
        documents = MinHashEvaluatorInput::loadDocuments(options.input_dir);
        durations.input_loading = secondsSince(input_start);
        computeScores(options, documents, pairs, durations);
        writeOutputs(options, pairs, durations, total_start);
        std::cout << "method=" << options.method << " documents=" << documents.size() << " pairs=" << pairs.size() << '\n';
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "MinHash evaluation failed: " << error.what() << '\n';
        return 1;
    }
}
