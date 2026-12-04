// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : test_shingler.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include <catch2/catch_test_macros.hpp>
#include "Shingler/Shingler.hpp"

TEST_CASE("Shingler builds exact five-token windows", "[unit][shingler]")
{
    MINHASH::Shingler shingler;
    const std::vector<std::string> tokens{"a", "b", "c", "d", "e", "f"};
    const std::unordered_set<std::string> expected{"a b c d e", "b c d e f"};
    REQUIRE(shingler.build(tokens) == expected);
}

TEST_CASE("Shingler handles exact, short and empty inputs", "[unit][shingler]")
{
    MINHASH::Shingler shingler;
    SECTION("exactly one window")
        REQUIRE(shingler.build({"a", "b", "c", "d", "e"}).size() == 1);
    SECTION("too few tokens")
        REQUIRE(shingler.build({"a", "b", "c", "d"}).empty());
    SECTION("empty input")
        REQUIRE(shingler.build({}).empty());
}

TEST_CASE("Shingler deduplicates repeated windows and accepts custom sizes", "[unit][shingler]")
{
    MINHASH::Shingler default_shingler;
    MINHASH::Shingler pair_shingler(2);
    REQUIRE(default_shingler.build({"a", "a", "a", "a", "a", "a"}).size() == 1);
    REQUIRE(pair_shingler.build({"a", "b", "c"}) == std::unordered_set<std::string>{"a b", "b c"});
}

TEST_CASE("Shingler rejects a zero window", "[unit][shingler]")
{
    REQUIRE_THROWS_AS(MINHASH::Shingler(0), std::invalid_argument);
}
