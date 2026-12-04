// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHash.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================
#include "MinHash.hpp"


std::uint64_t MINHASH::MinHash::hashShingle(const std::string &shingle) const
{
    std::uint64_t hash = 14695981039346656037ULL;
    unsigned char byte;

    for (char character : shingle) {
        byte = static_cast<unsigned char>(character);
        hash ^= byte;
        hash *= 1099511628211ULL;
    }
    return hash;
}

std::uint64_t MINHASH::MinHash::mixHash(std::uint64_t value) const
{
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31);
}



MINHASH::MinHash::MinHash(std::size_t signature_size, std::uint64_t seed)
{
    std::mt19937_64 generator(seed);
    std::size_t index;

    if (signature_size == 0)
        throw std::invalid_argument("Signature size must be positive");
    seeds_.resize(signature_size);
    for (index = 0; index < signature_size; ++index)
        seeds_[index] = generator();
}

std::vector<std::uint64_t> MINHASH::MinHash::compute(const std::unordered_set<std::string> &shingles) const
{
    std::vector<std::uint64_t> signature(seeds_.size(), std::numeric_limits<std::uint64_t>::max());
    std::uint64_t base_hash;
    std::uint64_t value;
    std::size_t index;

    if (shingles.empty())
        throw std::invalid_argument("Cannot hash an empty shingle set");
    for (const std::string &shingle : shingles) {
        base_hash = hashShingle(shingle);
        for (index = 0; index < seeds_.size(); ++index) {
            value = mixHash(base_hash ^ seeds_[index]);
            if (value < signature[index])
                signature[index] = value;
        }
    }
    return signature;
}

double MINHASH::MinHash::estimateSimilarity(const std::vector<std::uint64_t> &left, const std::vector<std::uint64_t> &right) const
{
    std::size_t matches = 0;
    std::size_t index;

    if (left.size() != seeds_.size() || right.size() != seeds_.size())
        throw std::invalid_argument("Incompatible signature sizes");
    for (index = 0; index < left.size(); ++index) {
        if (left[index] == right[index])
            ++matches;
    }
    return static_cast<double>(matches) / left.size();
}