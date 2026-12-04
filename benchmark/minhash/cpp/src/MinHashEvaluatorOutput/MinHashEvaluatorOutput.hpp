// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluatorOutput.hpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#pragma once
#include <filesystem>
#include <iosfwd>
#include <string>
#include <vector>
#include "MinHashEvaluator.hpp"

namespace MINHASH {

    class MinHashEvaluatorOutput {
        public:
            static void writePairCsv(const std::filesystem::path &path, const MinHashEvaluator::PairScores &pairs, const std::string &score_field);
            static void writeTimingsCsv(const std::filesystem::path &path, const MinHashEvaluator::Durations &durations);

        private:
            using PairScore = MinHashEvaluator::PairScore;

            static void writeCsvField(std::ostream &output, const std::string &value);
            static std::string unicodeVersion();
    };
}
