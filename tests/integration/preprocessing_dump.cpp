// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : preprocessing_dump.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include "preprocessing_dump.hpp"
#include <algorithm>
#include <fstream>
#include <iostream>
#include <iterator>
#include <unicode/uchar.h>
#include <unicode/uversion.h>
#include "Shingler/Shingler.hpp"
#include "TextPreprocessor/TextPreprocessor.hpp"

bool MINHASH::PreprocessingDump::readTextFile(const std::string &path, std::string &text)
{
    std::ifstream input(path, std::ios::binary);
    if (!input)
        return false;
    text.assign(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
    return true;
}

std::string MINHASH::PreprocessingDump::unicodeVersion()
{
    UVersionInfo version;
    char version_text[U_MAX_VERSION_STRING_LENGTH];

    u_getUnicodeVersion(version);
    u_versionToString(version, version_text);
    return version_text;
}

void MINHASH::PreprocessingDump::writeJsonString(std::ostream &output, const std::string &value)
{
    constexpr char hex_digits[] = "0123456789abcdef";
    output << '"';
    for (unsigned char character : value) {
        if (character == '"' || character == '\\')
            output << '\\' << character;
        else if (character < 0x20)
            output << "\\u00" << hex_digits[character >> 4] << hex_digits[character & 15];
        else
            output << character;
    }
    output << '"';
}

void MINHASH::PreprocessingDump::writeJsonStringArray(std::ostream &output, const std::vector<std::string> &values)
{
    output << '[';
    for (std::size_t index = 0; index < values.size(); ++index) {
        if (index != 0)
            output << ',';
        writeJsonString(output, values[index]);
    }
    output << ']';
}

int MINHASH::PreprocessingDump::run(int argc, char *argv[])
{
    std::string text;
    std::vector<std::string> sorted_shingles;
    MINHASH::TextPreprocessor processor;
    MINHASH::Shingler shingler;

    if (argc != 2) {
        std::cerr << "Usage: preprocessing_dump <text-file>\n";
        return 2;
    }
    if (!readTextFile(argv[1], text)) {
        std::cerr << "Cannot read input text file: " << argv[1] << '\n';
        return 2;
    }
    const auto tokens = processor.tokenize(text);
    const auto shingles = shingler.build(tokens);
    sorted_shingles.assign(shingles.begin(), shingles.end());
    std::sort(sorted_shingles.begin(), sorted_shingles.end());
    std::cout << "{\"icu_unicode_version\":";
    writeJsonString(std::cout, unicodeVersion());
    std::cout << ",\"tokens\":";
    writeJsonStringArray(std::cout, tokens);
    std::cout << ",\"shingles\":";
    writeJsonStringArray(std::cout, sorted_shingles);
    std::cout << "}\n";
    return 0;
}
