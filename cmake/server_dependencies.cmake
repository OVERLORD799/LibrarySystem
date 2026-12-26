# Only invoked when building the server. Offline builds can pre-populate this cache.
set(LIBRARY_DEPS_DIR "${PROJECT_SOURCE_DIR}/build/deps" CACHE PATH "Pinned header cache")

function(library_header target file url sha256)
    set(dest "${LIBRARY_DEPS_DIR}/${file}")
    get_filename_component(dir "${dest}" DIRECTORY)
    file(MAKE_DIRECTORY "${dir}")
    if(NOT EXISTS "${dest}")
        message(STATUS "Downloading ${file} from ${url}")
        file(DOWNLOAD "${url}" "${dest}.part" TLS_VERIFY ON
             EXPECTED_HASH "SHA256=${sha256}" TIMEOUT 120)
        file(RENAME "${dest}.part" "${dest}")
    endif()
    file(SHA256 "${dest}" actual)
    if(NOT actual STREQUAL sha256)
        message(FATAL_ERROR "SHA-256 mismatch: ${dest}. Inspect your header cache.")
    endif()
    add_library(${target} INTERFACE)
    target_include_directories(${target} SYSTEM INTERFACE "${LIBRARY_DEPS_DIR}")
endfunction()

library_header(cpp_httplib httplib.h
    https://raw.githubusercontent.com/yhirose/cpp-httplib/v0.72.0/httplib.h
    f80415b523826eba32ce12cbcea998e90b0af70074216335baa1b61c677e5ed6)
target_link_libraries(cpp_httplib INTERFACE ws2_32)
library_header(nlohmann_json nlohmann/json.hpp
    https://raw.githubusercontent.com/nlohmann/json/v3.12.0/single_include/nlohmann/json.hpp
    aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63)
find_package(ODBC REQUIRED)
