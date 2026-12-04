// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : test_minhash.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include <catch2/catch_test_macros.hpp>
#include "MinHash/MinHash.hpp"

TEST_CASE("MinHash produces the configured signature size", "[unit][minhash]")
{
    MINHASH::MinHash minhash(24, 17);
    REQUIRE(minhash.compute({"alpha", "beta"}).size() == 24);
}

TEST_CASE("MinHash signatures are reproducible and independent of insertion order", "[unit][minhash]")
{
    MINHASH::MinHash first(32, 91);
    MINHASH::MinHash second(32, 91);
    const std::unordered_set<std::string> left{"a", "b", "c"};
    const std::unordered_set<std::string> right{"c", "a", "b"};
    REQUIRE(first.compute(left) == second.compute(left));
    REQUIRE(first.compute(left) == first.compute(right));
    REQUIRE(first.compute(left) == first.compute(left));
}

TEST_CASE("MinHash similarity is symmetric and bounded", "[unit][minhash]")
{
    MINHASH::MinHash minhash(64, 5);
    const auto left = minhash.compute({"a", "b", "c"});
    const auto right = minhash.compute({"b", "c", "d"});
    const double forward = minhash.estimateSimilarity(left, right);
    REQUIRE(forward == minhash.estimateSimilarity(right, left));
    REQUIRE(forward >= 0.0);
    REQUIRE(forward <= 1.0);
    REQUIRE(minhash.estimateSimilarity(left, left) == 1.0);
}

TEST_CASE("MinHash rejects invalid signatures", "[unit][minhash]")
{
    REQUIRE_THROWS_AS(MINHASH::MinHash(0), std::invalid_argument);
    MINHASH::MinHash minhash(8);
    REQUIRE_THROWS_AS(minhash.compute({}), std::invalid_argument);
    REQUIRE_THROWS_AS(minhash.estimateSimilarity(std::vector<std::uint64_t>(7), std::vector<std::uint64_t>(8)), std::invalid_argument);
}
