// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluatorInput.hpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#pragma once
#include <array>
#include <cstddef>
#include <filesystem>
#include <nlohmann/json.hpp>
#include <string>
#include <unordered_set>
#include <vector>
#include "MinHashEvaluator.hpp"

namespace MINHASH {

    class MinHashEvaluatorInput {
        public:
            static MinHashEvaluator::DocumentList loadDocuments(const std::filesystem::path &input_dir);

        private:
            inline static constexpr std::array<const char *, 4> VARIANT_TYPES{"A", "B", "C", "D"};
            using Document = MinHashEvaluator::Document;
            using DocumentList = MinHashEvaluator::DocumentList;
            using SeenIds = MinHashEvaluator::SeenIds;
            using SourceIds = std::vector<std::string>;

            static void validateManifest(const std::filesystem::path &path, const SourceIds &source_ids, const SourceIds &distractor_ids);
            static void appendJsonLines(const std::filesystem::path &path, const std::string &kind, DocumentList &documents, SourceIds *source_ids, SeenIds &seen_ids);
            static void appendVariants(const std::filesystem::path &input_dir, const SourceIds &source_ids, DocumentList &documents, SeenIds &seen_ids);
            static Document parseDocument(const std::string &line, const std::filesystem::path &path, std::size_t line_number, const std::string &kind);
            static std::string requireString(const nlohmann::json &record, const char *field, const std::filesystem::path &path);
            static bool isSafeId(const std::string &id);
            static void addDocument(Document document, DocumentList &documents, SeenIds &seen_ids);
    };

}
