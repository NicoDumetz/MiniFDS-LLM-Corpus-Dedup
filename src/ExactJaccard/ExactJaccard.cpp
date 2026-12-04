// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : ExactJaccard.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include "ExactJaccard.hpp"

double MINHASH::ExactJaccard::similarity(const std::unordered_set<std::string> &left, const std::unordered_set<std::string> &right)
{
    const auto *smaller = &left;
    const auto *larger = &right;

    if (left.size() > right.size())
        std::swap(smaller, larger);
    std::size_t intersection_size = 0;
    for (const std::string &shingle : *smaller)
        intersection_size += larger->count(shingle);
    const std::size_t union_size = left.size() + right.size() - intersection_size;
    return union_size == 0 ? 1.0 : static_cast<double>(intersection_size) / static_cast<double>(union_size);
}
