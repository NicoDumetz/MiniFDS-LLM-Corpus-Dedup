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

include(CTest)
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
    add_test(NAME preprocessing_python_reference COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tests/integration/compare_preprocessing.py" "$<TARGET_FILE:preprocessing_dump>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures")
    set_tests_properties(preprocessing_python_reference PROPERTIES LABELS integration)
endif()
