# Prefer an explicit Qt6_DIR/CMAKE_PREFIX_PATH, then the optional project-local SDK.
list(APPEND CMAKE_PREFIX_PATH "${PROJECT_SOURCE_DIR}/build/deps/qt-6.12.1")
find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS Widgets Network)

add_executable(LibraryClient WIN32 main.cpp health_window.ui)
set_target_properties(LibraryClient PROPERTIES
    AUTOUIC ON
    RUNTIME_OUTPUT_DIRECTORY "${PROJECT_BINARY_DIR}/bin")
target_link_libraries(LibraryClient PRIVATE library_options Qt6::Widgets Qt6::Network)

# Copy only this app's Qt runtime and the Windows platform plug-in, per configuration.
add_custom_command(TARGET LibraryClient POST_BUILD
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different
        "$<TARGET_FILE:Qt6::Core>" "$<TARGET_FILE:Qt6::Gui>"
        "$<TARGET_FILE:Qt6::Widgets>" "$<TARGET_FILE:Qt6::Network>"
        "$<TARGET_FILE_DIR:LibraryClient>"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "$<TARGET_FILE_DIR:LibraryClient>/platforms"
    COMMAND "${CMAKE_COMMAND}" -E copy_if_different "$<TARGET_FILE:Qt6::QWindowsIntegrationPlugin>"
        "$<TARGET_FILE_DIR:LibraryClient>/platforms"
    VERBATIM)
