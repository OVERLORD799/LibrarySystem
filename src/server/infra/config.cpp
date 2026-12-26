#include "infra/config.hpp"
#include <fstream>
#include <nlohmann/json.hpp>
#include <stdexcept>

namespace library {
namespace {
using Json = nlohmann::json;

int readPositiveInt(const Json& value, int maximum) {
    if (!value.is_number_integer() || value < 1 || value > maximum) {
        throw std::runtime_error("Configuration number out of range");
    }
    return value.get<int>();
}

std::wstring connectionValue(const Json& value) {
    const std::string text = value.get<std::string>();
    if (text.empty() || text.size() > 512 || text.find_first_of(";{}\r\n") != std::string::npos
        || text.find('\0') != std::string::npos) {
        throw std::runtime_error("Invalid ODBC configuration value");
    }
    return std::filesystem::u8path(text).wstring();
}
}  // namespace

ServerConfig loadConfig(const std::filesystem::path& file) {
    std::ifstream input(file, std::ios::binary);
    if (!input) { throw std::runtime_error("Cannot read server configuration"); }
    try {
        const auto root = Json::parse(input);
        const auto& http = root.at("http");
        const auto& db = root.at("database");
        if (root.size() != 2 || http.size() != 1 || db.size() != 7
            || db.at("driver") != "ODBC Driver 18 for SQL Server"
            || db.at("trustedConnection") != true || db.at("encrypt") != true) {
            throw std::runtime_error("Unsupported server configuration");
        }
        return {readPositiveInt(http.at("port"), 65535),
                {connectionValue(db.at("driver")), connectionValue(db.at("server")),
                 connectionValue(db.at("name")), db.at("trustServerCertificate").get<bool>(),
                 readPositiveInt(db.at("timeoutSeconds"), 30)}};
    } catch (const Json::exception&) {
        // 不把配置文件中的原始内容写进日志。
        throw std::runtime_error("Invalid server JSON or missing configuration field");
    }
}
}  // namespace library
