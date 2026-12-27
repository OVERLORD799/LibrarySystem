# Only invoked when building the server. Offline builds can pre-populate this cache.
set(LIBRARY_DEPS_DIR "${PROJECT_SOURCE_DIR}/build/deps" CACHE PATH "Pinned dependency cache")

function(library_artifact file url sha256)
    set(dest "${LIBRARY_DEPS_DIR}/${file}")
    get_filename_component(dir "${dest}" DIRECTORY)
    file(MAKE_DIRECTORY "${dir}")
    if(NOT EXISTS "${dest}")
        message(STATUS "Downloading ${file} from ${url}")
        file(DOWNLOAD "${url}" "${dest}.part" TLS_VERIFY ON
             EXPECTED_HASH "SHA256=${sha256}" TIMEOUT 2400 INACTIVITY_TIMEOUT 90)
        file(RENAME "${dest}.part" "${dest}")
    endif()
    file(SHA256 "${dest}" actual)
    if(NOT actual STREQUAL sha256)
        message(FATAL_ERROR "SHA-256 mismatch: ${dest}. Inspect your dependency cache.")
    endif()
endfunction()

function(library_header target file url sha256)
    library_artifact("${file}" "${url}" "${sha256}")
    add_library(${target} INTERFACE)
    target_include_directories(${target} SYSTEM INTERFACE "${LIBRARY_DEPS_DIR}")
endfunction()

library_header(cpp_httplib httplib.h
    https://raw.githubusercontent.com/yhirose/cpp-httplib/v0.72.0/httplib.h
    f80415b523826eba32ce12cbcea998e90b0af70074216335baa1b61c677e5ed6)
target_link_libraries(cpp_httplib INTERFACE ws2_32)

# 此固定版本只有全局上限。仅在当前二进制目录给服务端读正文的一个调用点
# 接入逐请求预算，复用原库对 Content-Length、分块、解压和 413 的处理。
# 不改依赖缓存、不在并发请求中切换 server 的全局设置。上游接口漂移时阻止构建。
file(READ "${LIBRARY_DEPS_DIR}/httplib.h" http_header)
set(read_site "detail::read_content(strm, req, payload_max_length_, res.status,")
string(FIND "${http_header}" "${read_site}" read_offset)
if(read_offset LESS 0)
    message(FATAL_ERROR "Revalidate cpp-httplib request size handling before upgrading")
endif()
string(REPLACE "${read_site}"
    "detail::read_content(strm, req, (std::min)(payload_max_length_, ::library::http::bodyLimit(req.method, req.path)), res.status,"
    http_header "${http_header}")
set(http_include "${PROJECT_BINARY_DIR}/_deps/http")
file(MAKE_DIRECTORY "${http_include}")
file(CONFIGURE OUTPUT "${http_include}/httplib.h"
    CONTENT "#include \"infra/body_limits.hpp\"\n@http_header@" @ONLY NEWLINE_STYLE LF)
target_include_directories(cpp_httplib SYSTEM BEFORE INTERFACE "${http_include}")
unset(http_header)
library_header(nlohmann_json nlohmann/json.hpp
    https://raw.githubusercontent.com/nlohmann/json/v3.12.0/single_include/nlohmann/json.hpp
    aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63)
find_package(ODBC REQUIRED)

# 官方 MSVC v145 x64 动态库。固定 C ABI 的优化版，两种配置采用相同的实际密码成本。
set(sodium_zip "libsodium-1.0.23-msvc.zip")
library_artifact("${sodium_zip}"
    https://download.libsodium.org/libsodium/releases/libsodium-1.0.23-msvc.zip
    99500269599821142ec2391ee5b455c3b2a376b22a8230a5ba7e0da5443e5669)
library_artifact(libsodium-1.0.23.LICENSE
    https://raw.githubusercontent.com/jedisct1/libsodium/1.0.23-RELEASE/LICENSE
    508a76d186356c0dd807a670ef510964f8724557024796a2c426c6c0e19ab683)
set(sodium_root "${PROJECT_BINARY_DIR}/_deps/sodium-1.0.23")
set(sodium_dynamic "libsodium/x64/Release/v145/dynamic")
file(ARCHIVE_EXTRACT INPUT "${LIBRARY_DEPS_DIR}/${sodium_zip}" DESTINATION "${sodium_root}"
    PATTERNS "libsodium/include/*" "${sodium_dynamic}/libsodium.dll" "${sodium_dynamic}/libsodium.lib")
add_library(sodium::sodium SHARED IMPORTED GLOBAL)
set_target_properties(sodium::sodium PROPERTIES
    INTERFACE_INCLUDE_DIRECTORIES "${sodium_root}/libsodium/include"
    IMPORTED_IMPLIB "${sodium_root}/${sodium_dynamic}/libsodium.lib"
    IMPORTED_LOCATION "${sodium_root}/${sodium_dynamic}/libsodium.dll")
function(library_deploy_sodium target)
    add_custom_command(TARGET ${target} POST_BUILD
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:sodium::sodium>"
            "${LIBRARY_DEPS_DIR}/libsodium-1.0.23.LICENSE" "$<TARGET_FILE_DIR:${target}>"
        VERBATIM)
endfunction()
