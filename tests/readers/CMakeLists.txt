if(TARGET readers_service)
    add_executable(reader_service_test reader_service_test.cpp)
    target_link_libraries(reader_service_test PRIVATE readers_service)
    library_deploy_sodium(reader_service_test)
    add_test(NAME readers_service COMMAND reader_service_test)
endif()

# 单独的离屏联调目标。正式客户端不带驱动，默认构建不要求 Qt Test。
option(LIBRARY_READER_OFFSCREEN_TEST "Build an isolated reader pages driver" OFF)
if(TARGET LibraryClient AND LIBRARY_READER_OFFSCREEN_TEST)
    list(APPEND CMAKE_PREFIX_PATH "${PROJECT_SOURCE_DIR}/build/deps/qt-6.12.1")
    find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS Widgets Network Svg Test)
    set(client "${PROJECT_SOURCE_DIR}/src/client")
    add_executable(reader_ui_test qt_driver.cpp
        "${client}/api_client.cpp" "${client}/auth_api.cpp" "${client}/business_api.cpp"
        "${client}/list_page.cpp" "${client}/list_page.ui" "${client}/artwork.cpp"
        "${client}/readers/pages.cpp" "${client}/readers/reader_editor.cpp"
        "${client}/readers/reader_editor.ui" "${client}/resources.qrc")
    set_target_properties(reader_ui_test PROPERTIES AUTOMOC ON AUTOUIC ON AUTORCC ON)
    target_include_directories(reader_ui_test PRIVATE "${client}")
    target_link_libraries(reader_ui_test PRIVATE library_options Qt6::Widgets Qt6::Network Qt6::Svg Qt6::Test)
    add_custom_command(TARGET reader_ui_test POST_BUILD
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different
            "$<TARGET_FILE:Qt6::Core>" "$<TARGET_FILE:Qt6::Gui>" "$<TARGET_FILE:Qt6::Widgets>"
            "$<TARGET_FILE:Qt6::Network>" "$<TARGET_FILE:Qt6::Svg>" "$<TARGET_FILE:Qt6::Test>"
            "$<TARGET_FILE_DIR:reader_ui_test>"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "$<TARGET_FILE_DIR:reader_ui_test>/platforms"
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::QOffscreenIntegrationPlugin>"
            "$<TARGET_FILE_DIR:reader_ui_test>/platforms"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "$<TARGET_FILE_DIR:reader_ui_test>/imageformats" "$<TARGET_FILE_DIR:reader_ui_test>/iconengines"
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::QSvgPlugin>" "$<TARGET_FILE_DIR:reader_ui_test>/imageformats"
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::QSvgIconPlugin>" "$<TARGET_FILE_DIR:reader_ui_test>/iconengines" VERBATIM)
endif()
