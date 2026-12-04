// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : test_pipeline.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================
#include <catch2/catch_test_macros.hpp>
#include "MinHash/MinHash.hpp"
#include "Shingler/Shingler.hpp"
#include "TextPreprocessor/TextPreprocessor.hpp"

TEST_CASE("Pipeline gives identical signatures to normalized-equivalent texts", "[functional]")
{
    MINHASH::TextPreprocessor processor;
    MINHASH::Shingler shingler;
    MINHASH::MinHash minhash(128, 42);
    const auto first = shingler.build(processor.tokenize("The quick brown fox jumps over the lazy dog."));
    const auto second = shingler.build(processor.tokenize("THE   QUICK brown fox jumps over the lazy dog."));
    REQUIRE(first == second);
    REQUIRE(minhash.estimateSimilarity(minhash.compute(first), minhash.compute(second)) == 1.0);
}

TEST_CASE("Pipeline handles a controlled shared passage and exact Jaccard", "[functional]")
{
    MINHASH::TextPreprocessor processor;
    MINHASH::Shingler shingler;
    MINHASH::MinHash minhash(128, 42);
    std::size_t shared = 0;
    const auto left = shingler.build(processor.tokenize("one two three four five six seven"));
    const auto right = shingler.build(processor.tokenize("one two three four five alpha beta"));
    for (const auto &shingle : left)
        shared += right.count(shingle);
    REQUIRE(left.size() == 3);
    REQUIRE(right.size() == 3);
    REQUIRE(shared == 1);
    REQUIRE(static_cast<double>(shared) / (left.size() + right.size() - shared) == 1.0 / 5.0);
    const double estimate = minhash.estimateSimilarity(minhash.compute(left), minhash.compute(right));
    REQUIRE(estimate >= 0.0);
    REQUIRE(estimate <= 1.0);
}

TEST_CASE("Pipeline recognizes disjoint and too-short documents", "[functional]")
{
    MINHASH::TextPreprocessor processor;
    MINHASH::Shingler shingler;
    MINHASH::MinHash minhash(32, 9);
    const auto left = shingler.build(processor.tokenize("a b c d e f"));
    const auto right = shingler.build(processor.tokenize("u v w x y z"));
    std::size_t shared = 0;
    for (const auto &shingle : left)
        shared += right.count(shingle);
    REQUIRE(shared == 0);
    REQUIRE(static_cast<double>(shared) / (left.size() + right.size() - shared) == 0.0);
    const auto short_document = shingler.build(processor.tokenize("only four tokens"));
    REQUIRE(short_document.empty());
    REQUIRE_THROWS_AS(minhash.compute(short_document), std::invalid_argument);
}
