add_library(loans_service STATIC loan_service.cpp)
target_link_libraries(loans_service PUBLIC library_domain)

add_library(loans_store STATIC sql_loan_store.cpp)
target_link_libraries(loans_store PUBLIC library_domain PRIVATE server_infra auth_store)

add_library(loans_http STATIC loan_handler.cpp)
target_link_libraries(loans_http PUBLIC loans_service PRIVATE server_http)
