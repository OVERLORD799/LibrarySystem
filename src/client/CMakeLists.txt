# Prefer an explicit Qt6_DIR/CMAKE_PREFIX_PATH, then the optional project-local SDK.
list(APPEND CMAKE_PREFIX_PATH "${PROJECT_SOURCE_DIR}/build/deps/qt-6.12.1")
find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS Widgets Network Svg)

add_executable(LibraryClient WIN32
    main.cpp api_client.cpp auth_api.cpp session_context.hpp client_controller.cpp
    business_api.cpp business_api.hpp list_page.cpp list_page.hpp list_page.ui
    login_window.cpp login_window.ui workspace_window.cpp workspace_window.ui
    artwork.cpp resources.qrc health_window.cpp health_window.ui)
target_include_directories(LibraryClient PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
set_target_properties(LibraryClient PROPERTIES
    AUTOUIC ON AUTOMOC ON AUTORCC ON
    RUNTIME_OUTPUT_DIRECTORY "${PROJECT_BINARY_DIR}/bin")
target_link_libraries(LibraryClient PRIVATE library_options Qt6::Widgets Qt6::Network Qt6::Svg)

# 驱动仅存在于单独配置的联调目录。默认发行程序不链接 Qt Test，也不接受测试参数。
option(LIBRARY_UI_DRIVER "Attach Qt Test to the integration client" OFF)
if(LIBRARY_UI_DRIVER)
    find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS Test)
    target_sources(LibraryClient PRIVATE "${PROJECT_SOURCE_DIR}/tests/gui_driver.cpp"
        "${PROJECT_SOURCE_DIR}/tests/business_gui_driver.cpp")
    target_compile_definitions(LibraryClient PRIVATE LIBRARY_UI_DRIVER)
    target_link_libraries(LibraryClient PRIVATE Qt6::Test)
    add_custom_command(TARGET LibraryClient POST_BUILD
        COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::Test>"
            "$<TARGET_FILE_DIR:LibraryClient>" VERBATIM)
endif()

# Copy only this app's Qt runtime and the Windows platform plug-in, per configuration.
add_custom_command(TARGET LibraryClient POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "$<TARGET_FILE:Qt6::Core>" "$<TARGET_FILE:Qt6::Gui>"
        "$<TARGET_FILE:Qt6::Widgets>" "$<TARGET_FILE:Qt6::Network>" "$<TARGET_FILE:Qt6::Svg>"
        "$<TARGET_FILE_DIR:LibraryClient>"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "$<TARGET_FILE_DIR:LibraryClient>/platforms"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::QWindowsIntegrationPlugin>"
        "$<TARGET_FILE_DIR:LibraryClient>/platforms"
    VERBATIM)

# 每棵开发树仅接入已交付的模块，集成后核验全套目标。
foreach(module IN ITEMS books readers loans)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/${module}/CMakeLists.txt")
        add_subdirectory("${module}")
        string(TOUPPER "${module}" module_upper)
        target_compile_definitions(LibraryClient PRIVATE "LIBRARY_HAS_${module_upper}")
    endif()
endforeach()
