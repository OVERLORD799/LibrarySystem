#pragma once

#include <filesystem>
#include <string>

namespace library {
struct DatabaseConfig {
    std::wstring driver;
    std::wstring server;
    std::wstring name;
    bool trustServerCertificate;
    int timeoutSeconds;
};

struct ServerConfig {
    int port;
    DatabaseConfig database;
};

ServerConfig loadConfig(const std::filesystem::path& file);
}  // namespace library
