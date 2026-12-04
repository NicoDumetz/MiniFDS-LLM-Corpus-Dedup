// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : test_exact_jaccard.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include <catch2/catch_test_macros.hpp>
#include "ExactJaccard/ExactJaccard.hpp"

TEST_CASE("Exact Jaccard counts intersections over five-token shingle sets", "[unit][exact-jaccard]")
{
    const std::unordered_set<std::string> left{"a b c d e", "b c d e f", "c d e f g"};
    const std::unordered_set<std::string> right{"a b c d e", "x y z q r"};
    REQUIRE(MINHASH::ExactJaccard::similarity(left, right) == 0.25);
    REQUIRE(MINHASH::ExactJaccard::similarity(right, left) == 0.25);
}

TEST_CASE("Exact Jaccard handles identical disjoint and empty shingle sets", "[unit][exact-jaccard]")
{
    const std::unordered_set<std::string> first{"one", "two"};
    const std::unordered_set<std::string> second{"red", "blue"};
    const std::unordered_set<std::string> empty;
    REQUIRE(MINHASH::ExactJaccard::similarity(first, first) == 1.0);
    REQUIRE(MINHASH::ExactJaccard::similarity(first, second) == 0.0);
    REQUIRE(MINHASH::ExactJaccard::similarity(empty, empty) == 1.0);
}
