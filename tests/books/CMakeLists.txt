if(TARGET books_service)
    add_executable(books_service_test book_service_test.cpp)
    target_link_libraries(books_service_test PRIVATE books_service)
    add_test(NAME books_service COMMAND books_service_test)
endif()

if(TARGET LibraryClient)
    find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS Core)
    add_executable(books_csv_test csv_test.cpp "${PROJECT_SOURCE_DIR}/src/client/books/csv.cpp")
    target_include_directories(books_csv_test PRIVATE "${PROJECT_SOURCE_DIR}/src/client")
    target_link_libraries(books_csv_test PRIVATE library_options Qt6::Core)
    add_custom_command(TARGET books_csv_test POST_BUILD
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::Core>"
                "$<TARGET_FILE_DIR:books_csv_test>" VERBATIM)
    add_test(NAME books_csv COMMAND books_csv_test)

    add_executable(books_replies_test replies_test.cpp "${PROJECT_SOURCE_DIR}/src/client/books/replies.cpp")
    target_include_directories(books_replies_test PRIVATE "${PROJECT_SOURCE_DIR}/src/client")
    target_link_libraries(books_replies_test PRIVATE library_options Qt6::Core)
    set_target_properties(books_replies_test PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/replies")
    add_custom_command(TARGET books_replies_test POST_BUILD
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::Core>"
                "$<TARGET_FILE_DIR:books_replies_test>" VERBATIM)
    add_test(NAME books_replies COMMAND books_replies_test)
endif()
