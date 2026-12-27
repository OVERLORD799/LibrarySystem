#include "infra/http.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <algorithm>
#include <charconv>
#include <cctype>

namespace library::http {
namespace {
struct Error { int status; const char* code; const char* message; };
Error describe(ErrorCode code) {
    switch (code) {
    case ErrorCode::invalidArgument:
        return {400, "INVALID_ARGUMENT", "请求字段、查询条件或标识无效。"};
    case ErrorCode::badCredentials:
    case ErrorCode::accountDisabled:
    case ErrorCode::unauthenticated:
        return {401, "UNAUTHENTICATED", "凭据无效或会话不可用。"};
    case ErrorCode::forbidden: return {403, "FORBIDDEN", "没有该操作的权限。"};
    case ErrorCode::notFound: return {404, "NOT_FOUND", "资源不存在。"};
    case ErrorCode::payloadTooLarge:
        return {413, "PAYLOAD_TOO_LARGE", "请求体超过本操作的字节上限。"};
    case ErrorCode::unsupportedMediaType:
        return {415, "UNSUPPORTED_MEDIA_TYPE", "请求体必须是 application/json。"};
    case ErrorCode::databaseUnavailable: return {503, "DB_UNAVAILABLE", "数据库暂不可用"};
    default: return {500, "INTERNAL_ERROR", "服务端处理失败。"};
    }
}
std::string lower(std::string text) {
    std::transform(text.begin(), text.end(), text.begin(),
        [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return text;
}
}  // namespace

void fail(httplib::Response& response, ErrorCode code) {
    const auto error = describe(code);
    response.status = error.status;
    if (error.status == 401) { response.set_header("WWW-Authenticate", "Bearer"); }
    const nlohmann::json payload = {{"error", {{"code", error.code}, {"message", error.message}}}};
    response.set_content(payload.dump(), "application/json; charset=utf-8");
}

std::string bearer(const httplib::Request& request) {
    if (request.get_header_value_count("Authorization") != 1) { return {}; }
    const auto header = request.get_header_value("Authorization");
    if (header.size() != 7 + 43 || lower(header.substr(0, 7)) != "bearer ") { return {}; }
    if (header.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", 7)
        != std::string::npos) { return {}; }
    return header.substr(7);
}

bool isJson(const httplib::Request& request) {
    if (request.get_header_value_count("Content-Type") != 1) { return false; }
    const auto type = lower(request.get_header_value("Content-Type"));
    auto trim = [](std::string text) {
        text.erase(0, text.find_first_not_of(" \t"));
        text.erase(text.find_last_not_of(" \t") + 1);
        return text;
    };
    const auto separator = type.find(';');
    if (trim(type.substr(0, separator)) != "application/json") { return false; }
    if (separator == std::string::npos) { return true; }
    const auto parameter = trim(type.substr(separator + 1));
    const auto equals = parameter.find('=');
    if (equals == std::string::npos || trim(parameter.substr(0, equals)) != "charset") { return false; }
    const auto encoding = trim(parameter.substr(equals + 1));
    return encoding == "utf-8" || encoding == "\"utf-8\"";
}

void configure(httplib::Server& server) {
    server.set_read_timeout(5);
    server.set_write_timeout(5);
    server.new_task_queue = [] { return new httplib::ThreadPool(4, 4, 32); };
    server.set_default_headers({{"Cache-Control", "no-store"}});
    // 在读取前拒绝已知大包。库在读取时还按实际累计字节限制分块正文。
    server.set_payload_max_length(maxBody);
    server.set_pre_routing_handler([](const httplib::Request& request, httplib::Response& response) {
        using Action = httplib::Server::HandlerResponse;
        if (request.has_header("Content-Length")) {
            const auto raw = request.get_header_value("Content-Length");
            std::size_t length = 0;
            const auto parsed = std::from_chars(raw.data(), raw.data() + raw.size(), length);
            if (parsed.ec == std::errc::result_out_of_range || length > maxBody) {
                fail(response, ErrorCode::payloadTooLarge);
                response.set_header("Connection", "close");
                return Action::Handled;
            }
            if (parsed.ec != std::errc{} || parsed.ptr != raw.data() + raw.size()) {
                fail(response, ErrorCode::invalidArgument);
                return Action::Handled;
            }
        }
        if (request.has_header("Content-Encoding") &&
            lower(request.get_header_value("Content-Encoding")) != "identity") {
            fail(response, ErrorCode::unsupportedMediaType);
            return Action::Handled;
        }
        return Action::Unhandled;
    });
    server.set_exception_handler([](const httplib::Request&, httplib::Response& response,
                                    std::exception_ptr) { fail(response, ErrorCode::internalError); });
    server.set_error_handler([](const httplib::Request&, httplib::Response& response) {
        if (!response.body.empty()) { return; }
        switch (response.status) {
        case 400: fail(response, ErrorCode::invalidArgument); break;
        case 404: fail(response, ErrorCode::notFound); break;
        case 413: fail(response, ErrorCode::payloadTooLarge); break;
        case 415: fail(response, ErrorCode::unsupportedMediaType); break;
        case 500: fail(response, ErrorCode::internalError); break;
        default: break;
        }
    });
}
}  // namespace library::http
