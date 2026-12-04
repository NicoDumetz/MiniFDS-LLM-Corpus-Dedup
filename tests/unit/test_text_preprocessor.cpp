// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : test_text_preprocessor.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include <catch2/catch_test_macros.hpp>
#include "TextPreprocessor/TextPreprocessor.hpp"

TEST_CASE("TextPreprocessor handles empty and whitespace-only input", "[unit][text-preprocessor]")
{
    MINHASH::TextPreprocessor processor;
    SECTION("empty text")
        REQUIRE(processor.tokenize("").empty());
    SECTION("whitespace-only text")
        REQUIRE(processor.tokenize(" \t\n\r").empty());
}

TEST_CASE("TextPreprocessor splits whitespace and preserves token order", "[unit][text-preprocessor]")
{
    MINHASH::TextPreprocessor processor;
    const std::vector<std::string> expected{"one", "two", "three", "four"};
    REQUIRE(processor.tokenize("one  two\tthree\nfour") == expected);
}

TEST_CASE("TextPreprocessor normalizes Unicode and folds case", "[unit][text-preprocessor]")
{
    MINHASH::TextPreprocessor processor;
    REQUIRE(processor.tokenize("caf\xC3\xA9") == processor.tokenize("cafe\xCC\x81"));
    REQUIRE(processor.tokenize("Stra\xC3\x9F" "e") == std::vector<std::string>{"strasse"});
}

TEST_CASE("TextPreprocessor recognizes Unicode whitespace", "[unit][text-preprocessor]")
{
    MINHASH::TextPreprocessor processor;
    REQUIRE(processor.tokenize("left\xC2\xA0" "right") == std::vector<std::string>{"left", "right"});
}

TEST_CASE("TextPreprocessor preserves punctuation and WikiText markers", "[unit][text-preprocessor]")
{
    MINHASH::TextPreprocessor processor;
    const std::vector<std::string> expected{"=", "word", "@-@", "17", "."};
    REQUIRE(processor.tokenize("= Word @-@ 17 .") == expected);
}
