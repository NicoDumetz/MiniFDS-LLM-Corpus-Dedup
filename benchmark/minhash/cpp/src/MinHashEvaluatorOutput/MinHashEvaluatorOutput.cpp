// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : MinHashEvaluatorOutput.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include "MinHashEvaluatorOutput.hpp"
#include <fstream>
#include <iomanip>
#include <limits>
#include <stdexcept>
#include <unicode/uchar.h>
#include <unicode/uversion.h>

void MINHASH::MinHashEvaluatorOutput::writeCsvField(std::ostream &output, const std::string &value)
{
    output << '"';
    for (char character : value) {
        if (character == '"')
            output << "\"\"";
        else
            output << character;
    }
    output << '"';
}

void MINHASH::MinHashEvaluatorOutput::writePairCsv(
    const std::filesystem::path &path, const MinHashEvaluator::PairScores &pairs, const std::string &score_field)
{
    std::ofstream output(path);
    if (!output)
        throw std::runtime_error("cannot create pair output: " + path.string());
    output << "left_id,right_id," << score_field << '\n' << std::setprecision(std::numeric_limits<double>::max_digits10);
    for (const PairScore &pair : pairs) {
        writeCsvField(output, pair.left_id);
        output << ',';
        writeCsvField(output, pair.right_id);
        output << ',' << pair.estimate << '\n';
    }
    output.close();
    if (!output)
        throw std::runtime_error("failed while writing pair output: " + path.string());
}

void MINHASH::MinHashEvaluatorOutput::writeTimingsCsv(const std::filesystem::path &path, const MinHashEvaluator::Durations &durations)
{
    std::ofstream output(path);
    if (!output)
        throw std::runtime_error("cannot create timing output: " + path.string());
    output << "phase,seconds,compiler,build_type,icu_version,icu_unicode_version\n" << std::setprecision(9);
    const std::vector<std::pair<std::string, double>> rows{
        {"input_loading", durations.input_loading}, {"shared_preprocessing", durations.shared_preprocessing},
        {"exact_pair_comparison", durations.exact_pair_comparison}, {"minhash_signature_construction", durations.minhash_signature_construction},
        {"minhash_pair_comparison", durations.minhash_pair_comparison}, {"output_writing", durations.output_writing},
        {"total_exact_computation", durations.total_exact_computation}, {"total_minhash_computation", durations.total_minhash_computation},
        {"total_runtime", durations.total_runtime}
    };
    const std::string unicode_version = unicodeVersion();
    for (const auto &[phase, seconds] : rows) {
        output << phase << ',' << seconds << ',' << MINIFDS_COMPILER_INFO << ',' << MINIFDS_BUILD_TYPE << ',' << MINIFDS_ICU_VERSION;
        output << ',' << unicode_version << '\n';
    }
}

std::string MINHASH::MinHashEvaluatorOutput::unicodeVersion()
{
    UVersionInfo version;
    char version_text[U_MAX_VERSION_STRING_LENGTH];
    u_getUnicodeVersion(version);
    u_versionToString(version, version_text);
    return version_text;
}

