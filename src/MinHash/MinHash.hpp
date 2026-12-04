// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHash.hpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================
#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <unordered_set>
#include <vector>
#include <limits>
#include <random>
#include <stdexcept>

namespace MINHASH {

    class MinHash {
        public:
            explicit MinHash(std::size_t signature_size = 128, std::uint64_t seed = 42);

            std::vector<std::uint64_t> compute(const std::unordered_set<std::string> &shingles) const;

            double estimateSimilarity(const std::vector<std::uint64_t> &left, const std::vector<std::uint64_t> &right) const;
        private:
            std::uint64_t hashShingle(const std::string &shingle) const;
            std::uint64_t mixHash(std::uint64_t value) const;


        private:
            std::vector<std::uint64_t> seeds_;
    };
}