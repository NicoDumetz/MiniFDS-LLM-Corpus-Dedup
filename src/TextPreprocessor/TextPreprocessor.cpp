// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : TextPreprocessor.cpp
// Project     : MiniFDS-LLM-Corpus-Dedup
// Author      : Nicolas Dumetz
//
// Created     : Friday December 04 2026
//
// ===========================================================================

#include "TextPreprocessor.hpp"



icu::UnicodeString MINHASH::TextPreprocessor::normalizeText(std::string_view text)
{
    UErrorCode status = U_ZERO_ERROR;
    const icu::Normalizer2 *normalizer;
    icu::UnicodeString input;
    icu::UnicodeString normalized;
    icu::UnicodeString folded;

    if (text.size() > static_cast<std::size_t>(
            std::numeric_limits<int32_t>::max()))
        throw std::length_error("Text exceeds ICU size limit");
    normalizer = icu::Normalizer2::getNFCInstance(status);
    if (U_FAILURE(status))
        throw std::runtime_error(u_errorName(status));
    input = icu::UnicodeString::fromUTF8(icu::StringPiece(text.data(), static_cast<int32_t>(text.size())));
    normalizer->normalize(input, normalized, status);
    if (U_FAILURE(status))
        throw std::runtime_error(u_errorName(status));
    normalized.foldCase();
    normalizer->normalize(normalized, folded, status);
    if (U_FAILURE(status))
        throw std::runtime_error(u_errorName(status));
    return folded;
}

std::vector<std::string> MINHASH::TextPreprocessor::tokenize(std::string_view text) const
{
    std::vector<std::string> tokens;
    icu::UnicodeString normalized = const_cast<TextPreprocessor *>(this)->normalizeText(text);
    icu::UnicodeString current;
    std::string token;
    int32_t position = 0;
    UChar32 character;

    while (position < normalized.length()) {
        character = normalized.char32At(position);
        position += U16_LENGTH(character);

        if (!(u_isUWhiteSpace(character) || (character >= 0x001C && character <= 0x001F))) {
            current.append(character);
            continue;
        }
        if (current.isEmpty())
            continue;

        token.clear();
        current.toUTF8String(token);
        tokens.push_back(token);
        current.remove();
    }

    if (!current.isEmpty()) {
        token.clear();
        current.toUTF8String(token);
        tokens.push_back(token);
    }
    return tokens;
}