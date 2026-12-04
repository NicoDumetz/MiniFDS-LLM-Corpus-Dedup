// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluatorInput.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include "MinHashEvaluatorInput.hpp"
#include <algorithm>
#include <fstream>
#include <stdexcept>
#include <utility>

std::string MINHASH::MinHashEvaluatorInput::requireString(const nlohmann::json &record, const char *field, const std::filesystem::path &path)
{
    if (!record.contains(field) || !record[field].is_string())
        throw std::runtime_error(path.string() + ": field '" + field + "' must be a string");
    return record[field].get<std::string>();
}

bool MINHASH::MinHashEvaluatorInput::isSafeId(const std::string &id)
{
    return !id.empty() && std::all_of(id.begin(), id.end(), [](unsigned char character) {
        return ((character >= 'A' && character <= 'Z') || (character >= 'a' && character <= 'z')) ||
            (character >= '0' && character <= '9') || character == '.' || character == '_' || character == '-';
    });
}

MINHASH::MinHashEvaluatorInput::Document MINHASH::MinHashEvaluatorInput::parseDocument(const std::string &line, const std::filesystem::path &path, std::size_t line_number, const std::string &kind)
{
    const std::string location = path.string() + ":" + std::to_string(line_number);
    const auto record = nlohmann::json::parse(line);
    const std::string base_id = requireString(record, "id", path);
    const std::string text = requireString(record, "text", path);

    if (!record.is_object())
        throw std::runtime_error(location + ": record must be a JSON object");
    if (!record.contains("split") || !record["split"].is_string() || !record.contains("token_count") ||
        !record["token_count"].is_number_unsigned() || !record.contains("length_category") || !record["length_category"].is_string())
        throw std::runtime_error(location + ": split, token_count, or length_category has an invalid type");
    if (requireString(record, "role", path) != kind)
        throw std::runtime_error(location + ": role must be '" + kind + "'");
    if (!isSafeId(base_id) || requireString(record, "title", path).empty() || text.find_first_not_of(" \t\r\n") == std::string::npos)
        throw std::runtime_error(location + ": id, title, and text must be nonempty and the ID must be safe");
    return Document{kind + ":" + base_id, text, {}, {}};
}

void MINHASH::MinHashEvaluatorInput::addDocument(Document document, DocumentList &documents, SeenIds &seen_ids)
{
    if (!seen_ids.insert(document.id).second)
        throw std::runtime_error("duplicate document identifier: " + document.id);
    documents.push_back(std::move(document));
}

void MINHASH::MinHashEvaluatorInput::appendJsonLines(const std::filesystem::path &path, const std::string &kind, DocumentList &documents, SourceIds *source_ids, SeenIds &seen_ids)
{
    std::ifstream input(path);
    std::string line;
    std::size_t line_number = 0;

    if (!input)
        throw std::runtime_error("required input file is missing or unreadable: " + path.string());
    while (std::getline(input, line)) {
        ++line_number;
        if (line.empty())
            throw std::runtime_error(path.string() + ":" + std::to_string(line_number) + ": blank JSONL record");
        try {
            Document document = parseDocument(line, path, line_number, kind);
            if (source_ids != nullptr)
                source_ids->push_back(document.id.substr(kind.size() + 1));
            addDocument(std::move(document), documents, seen_ids);
        } catch (const nlohmann::json::exception &error) {
            throw std::runtime_error(path.string() + ":" + std::to_string(line_number) + ": invalid JSON: " + error.what());
        }
    }
    if (!input.eof())
        throw std::runtime_error("error while reading input file: " + path.string());
}

void MINHASH::MinHashEvaluatorInput::appendVariants(const std::filesystem::path &input_dir, const SourceIds &source_ids, DocumentList &documents, SeenIds &seen_ids)
{
    const auto variant_dir = input_dir / "variants";

    if (!std::filesystem::is_directory(variant_dir))
        throw std::runtime_error("required variants directory is missing: " + variant_dir.string());
    for (const std::string &source_id : source_ids) {
        for (const char *variant_type : VARIANT_TYPES) {
            const auto path = variant_dir / (source_id + "_" + variant_type + ".json");
            std::ifstream input(path);
            if (!input)
                throw std::runtime_error("required variant file is missing or unreadable: " + path.string());
            try {
                const auto record = nlohmann::json::parse(input);
                if (!record.is_object())
                    throw std::runtime_error(path.string() + ": root must be a JSON object");
                if (requireString(record, "source_id", path) != source_id || requireString(record, "variant_type", path) != variant_type)
                    throw std::runtime_error(path.string() + ": variant identifiers do not match the expected filename");
                const std::string text = requireString(record, "text", path);
                if (text.find_first_not_of(" \t\r\n") == std::string::npos)
                    throw std::runtime_error(path.string() + ": text must be nonempty");
                addDocument(Document{"variant:" + source_id + "_" + variant_type, text, {}, {}}, documents, seen_ids);
            } catch (const nlohmann::json::exception &error) {
                throw std::runtime_error(path.string() + ": invalid JSON: " + error.what());
            }
        }
    }
}

MINHASH::MinHashEvaluatorInput::DocumentList MINHASH::MinHashEvaluatorInput::loadDocuments(const std::filesystem::path &input_dir)
{
    DocumentList documents;
    SourceIds source_ids;
    SourceIds distractor_ids;
    SeenIds seen_ids;

    appendJsonLines(input_dir / "sources.jsonl", "source", documents, &source_ids, seen_ids);
    appendJsonLines(input_dir / "distractors.jsonl", "distractor", documents, &distractor_ids, seen_ids);
    validateManifest(input_dir / "selection_manifest.json", source_ids, distractor_ids);
    appendVariants(input_dir, source_ids, documents, seen_ids);
    if (documents.empty())
        throw std::runtime_error("benchmark input contains no documents");
    std::sort(documents.begin(), documents.end(), [](const Document &left, const Document &right) { return left.id < right.id; });
    return documents;
}

void MINHASH::MinHashEvaluatorInput::validateManifest(const std::filesystem::path &path, const SourceIds &source_ids, const SourceIds &distractor_ids)
{
    std::ifstream input(path);

    if (!input)
        throw std::runtime_error("required selection manifest is missing or unreadable: " + path.string());
    try {
        const auto manifest = nlohmann::json::parse(input);
        if (!manifest.is_object() || !manifest.contains("roles") || !manifest["roles"].is_object())
            throw std::runtime_error(path.string() + ": manifest must contain a roles object");
        const auto read_ids = [&](const char *role) {
            if (!manifest["roles"].contains(role) || !manifest["roles"][role].is_array())
                throw std::runtime_error(path.string() + ": roles." + role + " must be an array");
            std::unordered_set<std::string> ids;
            for (const auto &value : manifest["roles"][role]) {
                if (!value.is_string() || !isSafeId(value.get<std::string>()) || !ids.insert(value.get<std::string>()).second)
                    throw std::runtime_error(path.string() + ": roles." + role + " contains an invalid or duplicate ID");
            }
            return ids;
        };
        const std::unordered_set<std::string> expected_sources = read_ids("sources");
        const std::unordered_set<std::string> expected_distractors = read_ids("distractors");
        const SeenIds actual_sources(source_ids.begin(), source_ids.end());
        const SeenIds actual_distractors(distractor_ids.begin(), distractor_ids.end());
        if (expected_sources != actual_sources || expected_distractors != actual_distractors)
            throw std::runtime_error(path.string() + ": role IDs do not match sources.jsonl and distractors.jsonl");
    } catch (const nlohmann::json::exception &error) {
        throw std::runtime_error(path.string() + ": invalid JSON: " + error.what());
    }
}
