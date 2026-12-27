cmake_minimum_required(VERSION 3.23)
project(ReleaseReplayClocks LANGUAGES CXX)
# Test-only processes use their own database literals. No production target is rebuilt here.
set(server "${RC}/src/server")
set(common "${server}/Release")
set(loans "${server}/loans/Release")
set(sodium "${RC}/_deps/sodium-1.0.23/libsodium/x64/Release/v145/dynamic/libsodium.lib")
function(replay_clock target folder)
    add_executable(${target} "${STAGE}/tests/${folder}${target}.cpp")
    target_compile_features(${target} PRIVATE cxx_std_17)
    target_compile_definitions(${target} PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN UNICODE _UNICODE _WIN32_WINNT=0x0A00)
    target_compile_options(${target} PRIVATE /utf-8 /Zc:__cplusplus /bigobj /permissive-)
    target_include_directories(${target} PRIVATE "${SOURCE}/include" "${SOURCE}/src/server" "${RC}/_deps/http" "${DEPS}")
    target_link_libraries(${target} PRIVATE "${common}/server_http.lib" "${common}/auth_store.lib"
        "${common}/server_infra.lib" "${common}/health_service.lib" "${common}/auth_service.lib"
        "${sodium}" ws2_32 odbc32)
    set_target_properties(${target} PROPERTIES RUNTIME_OUTPUT_DIRECTORY_RELEASE "${STAGE}/build/tests/${folder}Release")
    add_custom_command(TARGET ${target} POST_BUILD COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${RC}/bin/Release/libsodium.dll" "$<TARGET_FILE_DIR:${target}>")
endfunction()
replay_clock(auth_clock_server "")
replay_clock(loan_clock_server "loans/")
target_link_libraries(loan_clock_server PRIVATE "${loans}/loans_http.lib" "${loans}/loans_service.lib" "${loans}/loans_store.lib")
