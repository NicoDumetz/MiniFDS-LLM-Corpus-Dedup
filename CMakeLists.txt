# ===========================================================================
#
# ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
# ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
#    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
#    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
#    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
#    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
#
# File        : CMakeLists.txt
# Project     : MiniFDS-LLM-Corpus-Dedup
# Author      : Nicolas Dumetz
#
# Created     : Friday December 04 2026
#
# ===========================================================================

cmake_minimum_required(VERSION 3.26)

project(MiniFDSLLMCorpusDedup LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
option(MINIFDS_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)
option(BUILD_MINHASH_EVALUATOR "Make the dedicated MinHash evaluation executable available" OFF)

include(CTest)

if(MINIFDS_ENABLE_SANITIZERS)
    if(NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
        message(FATAL_ERROR "Sanitizers require a GCC or Clang compiler.")
    endif()
    add_compile_options(-fsanitize=address,undefined -fno-omit-frame-pointer)
    add_link_options(-fsanitize=address,undefined)
endif()

find_package(ICU REQUIRED COMPONENTS uc i18n)

file(GLOB_RECURSE PROJECT_SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")
file(GLOB_RECURSE PROJECT_HEADERS CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.hpp" "${CMAKE_CURRENT_SOURCE_DIR}/src/*.h")

add_library(minifds_core STATIC ${PROJECT_SOURCES} ${PROJECT_HEADERS})
target_include_directories(minifds_core PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(minifds_core PUBLIC ICU::uc ICU::i18n)

add_executable(minifds main.cpp)
target_link_libraries(minifds PRIVATE minifds_core)

if(BUILD_MINHASH_EVALUATOR OR BUILD_TESTING)
    find_package(nlohmann_json 3.11 REQUIRED)
    add_executable(evaluate_minhash EXCLUDE_FROM_ALL
        benchmark/minhash/cpp/main.cpp
        benchmark/minhash/cpp/src/MinHashEvaluator/MinHashEvaluator.cpp
        benchmark/minhash/cpp/src/MinHashEvaluatorInput/MinHashEvaluatorInput.cpp
        benchmark/minhash/cpp/src/MinHashEvaluatorOutput/MinHashEvaluatorOutput.cpp
    )
    target_include_directories(evaluate_minhash PRIVATE
        benchmark/minhash/cpp/src/MinHashEvaluator
        benchmark/minhash/cpp/src/MinHashEvaluatorInput
        benchmark/minhash/cpp/src/MinHashEvaluatorOutput
    )
    target_link_libraries(evaluate_minhash PRIVATE minifds_core nlohmann_json::nlohmann_json)
    target_compile_definitions(evaluate_minhash PRIVATE MINIFDS_COMPILER_INFO="${CMAKE_CXX_COMPILER_ID}-${CMAKE_CXX_COMPILER_VERSION}" MINIFDS_BUILD_TYPE="$<CONFIG>" MINIFDS_ICU_VERSION="${ICU_VERSION}")
endif()

if(BUILD_TESTING)
    include(FetchContent)
    if(NOT FETCHCONTENT_BASE_DIR)
        set(FETCHCONTENT_BASE_DIR "${PROJECT_SOURCE_DIR}/build/_deps" CACHE PATH "Shared source cache for fetched test dependencies")
    endif()
    set(CATCH_BUILD_TESTING OFF CACHE BOOL "" FORCE)
    set(CATCH_INSTALL_DOCS OFF CACHE BOOL "" FORCE)
    set(CATCH_INSTALL_EXTRAS OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(Catch2 GIT_REPOSITORY https://github.com/catchorg/Catch2.git GIT_TAG v3.7.1 GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(Catch2)
    list(APPEND CMAKE_MODULE_PATH "${catch2_SOURCE_DIR}/extras")
    include(Catch)

    function(add_test_directory test_category)
        file(GLOB test_files CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/tests/${test_category}/test_*.cpp")
        foreach(test_file IN LISTS test_files)
            get_filename_component(test_name "${test_file}" NAME_WE)
            set(test_target "${test_category}_${test_name}")
            add_executable("${test_target}" "${test_file}")
            target_link_libraries("${test_target}" PRIVATE minifds_core Catch2::Catch2WithMain)
            catch_discover_tests("${test_target}" PROPERTIES LABELS "${test_category}")
        endforeach()
    endfunction()

    add_test_directory(unit)
    add_test_directory(functional)
    add_test_directory(integration)

    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    add_executable(preprocessing_dump tests/integration/preprocessing_dump.cpp tests/integration/preprocessing_dump_main.cpp)
    target_link_libraries(preprocessing_dump PRIVATE minifds_core)
    add_dependencies(preprocessing_dump evaluate_minhash)
    add_test(NAME preprocessing_python_reference COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/compare_preprocessing.py" "$<TARGET_FILE:preprocessing_dump>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures")
    set_tests_properties(preprocessing_python_reference PROPERTIES LABELS integration)
    add_test(NAME minhash_evaluation_fixture COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/test_minhash_evaluation.py" "$<TARGET_FILE:evaluate_minhash>")
    set_tests_properties(minhash_evaluation_fixture PROPERTIES LABELS integration)
    add_test(NAME minhash_results_metrics COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/test_minhash_results.py")
    set_tests_properties(minhash_results_metrics PROPERTIES LABELS integration)
endif()
