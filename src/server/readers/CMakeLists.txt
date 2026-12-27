add_library(readers_service STATIC reader_service.cpp)
target_link_libraries(readers_service PUBLIC library_domain auth_service)

add_library(readers_store STATIC sql_reader_store.cpp)
target_link_libraries(readers_store PUBLIC library_domain PRIVATE server_infra auth_store)

add_library(readers_http STATIC reader_handler.cpp)
target_link_libraries(readers_http PUBLIC readers_service PRIVATE server_http)
