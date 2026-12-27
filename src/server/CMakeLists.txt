add_library(library_domain INTERFACE)
target_include_directories(library_domain INTERFACE
    "${PROJECT_SOURCE_DIR}/include" "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(library_domain INTERFACE library_options)

add_library(health_service STATIC health/health_service.cpp)
target_link_libraries(health_service PUBLIC library_domain)

add_library(server_infra STATIC infra/config.cpp infra/local_input.cpp infra/odbc.cpp infra/odbc_health_store.cpp)
target_link_libraries(server_infra PUBLIC library_domain PRIVATE nlohmann_json ODBC::ODBC)

add_library(auth_store STATIC auth/sql_auth_store.cpp)
target_link_libraries(auth_store PUBLIC library_domain PRIVATE server_infra)

add_library(auth_service STATIC
    auth/auth_service.cpp auth/password_hasher.cpp auth/session_registry.cpp)
target_link_libraries(auth_service PUBLIC library_domain PRIVATE sodium::sodium)

add_library(server_http STATIC
    infra/http.cpp infra/business_http.cpp health/health_handler.cpp auth/auth_handler.cpp)
target_link_libraries(server_http PUBLIC health_service auth_service cpp_httplib nlohmann_json)

add_executable(LibraryServer main.cpp)
target_link_libraries(LibraryServer PRIVATE server_http auth_store server_infra)
library_deploy_sodium(LibraryServer)
set_target_properties(LibraryServer PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${PROJECT_BINARY_DIR}/bin")
set(example "${PROJECT_SOURCE_DIR}/config/server.example.json")
# MSBuild 增量构建也应同步示例配置，避免仅改 JSON 时沿用旧库名。
add_custom_target(server_config
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${PROJECT_BINARY_DIR}/bin/$<CONFIG>"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "${example}" "${PROJECT_BINARY_DIR}/bin/$<CONFIG>/server.example.json"
    VERBATIM)
add_dependencies(LibraryServer server_config)

# 每棵开发树仅接入已交付的模块，集成后核验全套目标。
foreach(module IN ITEMS books readers loans)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/${module}/CMakeLists.txt")
        add_subdirectory("${module}")
        string(TOUPPER "${module}" module_upper)
        target_compile_definitions(LibraryServer PRIVATE "LIBRARY_HAS_${module_upper}")
        target_link_libraries(LibraryServer PRIVATE "${module}_http" "${module}_store")
    endif()
endforeach()
