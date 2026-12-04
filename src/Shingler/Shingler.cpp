// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : Shingler.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================
#include "Shingler.hpp"


MINHASH::Shingler::Shingler(std::size_t size)
    : size_(size)
{
    if (size_ == 0)
        throw std::invalid_argument("Shingle size must be positive");
}

std::unordered_set<std::string> MINHASH::Shingler::build(const std::vector<std::string> &tokens) const
{
    std::unordered_set<std::string> shingles;
    std::string shingle;
    std::size_t count;
    std::size_t start;
    std::size_t offset;

    if (tokens.size() < size_)
        return shingles;
    count = tokens.size() - size_ + 1;
    shingles.reserve(count);
    for (start = 0; start < count; ++start) {
        shingle.clear();
        for (offset = 0; offset < size_; ++offset) {
            if (offset != 0)
                shingle += ' ';
            shingle += tokens[start + offset];
        }
        shingles.insert(shingle);
    }
    return shingles;
}