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
    case ErrorCode::duplicate: return {409, "DUPLICATE", "该名称、编号或书号已存在。"};
    case ErrorCode::inUse: return {409, "IN_USE", "已有记录引用此项，无法删除。"};
    case ErrorCode::readerInactive: return {409, "READER_INACTIVE", "当前读者已暂停新增借阅。"};
    case ErrorCode::noAvailableCopy: return {409, "NO_AVAILABLE_COPY", "暂无可借副本，请刷新库存。"};
    case ErrorCode::loanNotActive: return {409, "LOAN_NOT_ACTIVE", "借阅已结束，请刷新记录。"};
    case ErrorCode::cancellationWindowExpired:
        return {409, "CANCELLATION_WINDOW_EXPIRED", "已超过十分钟撤销时限，请办理归还。"};
    case ErrorCode::duplicateLoginName: return {409, "DUPLICATE_LOGIN_NAME", "该登录名已被占用，请更换读者编号。"};
    case ErrorCode::borrowLimitReached: return {409, "BORROW_LIMIT_REACHED", "已达到可借上限，请先归还图书。"};
    case ErrorCode::invalidBatch: return {400, "INVALID_BATCH", "副本记录有误，请检查后再提交。"};
    case ErrorCode::batchSizeExceeded: return {400, "BATCH_SIZE_EXCEEDED", "单批最多新增 1000 册。"};
    case ErrorCode::commitUnknown: return {503, "COMMIT_UNKNOWN", "提交结果未确认，请先查询最新记录，避免重复操作。"};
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
    fail(response, Failure{code});
}
void fail(httplib::Response& response, const Failure& failure) {
    const auto error = describe(failure.code);
    response.status = error.status;
    if (error.status == 401) { response.set_header("WWW-Authenticate", "Bearer"); }
    nlohmann::json payload = {{"error", {{"code", error.code}, {"message", error.message}}}};
    if (failure.code == ErrorCode::invalidBatch) {
        if (failure.issues.empty()) { return fail(response, ErrorCode::internalError); }
        auto& issues = payload["error"]["issues"] = nlohmann::json::array();
        for (const auto& issue : failure.issues) {
            issues.push_back({{"recordNumber", issue.recordNumber},
                {"sourceLine", issue.sourceLine ? nlohmann::json(*issue.sourceLine) : nlohmann::json(nullptr)},
                {"field", issue.field}, {"reason", issue.reason}});
        }
    }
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
    server.set_payload_max_length(maxBatchBody);
    server.set_pre_routing_handler([](const httplib::Request& request, httplib::Response& response) {
        using Action = httplib::Server::HandlerResponse;
        if (request.has_header("Content-Length")) {
            const auto raw = request.get_header_value("Content-Length");
            std::size_t length = 0;
            const auto parsed = std::from_chars(raw.data(), raw.data() + raw.size(), length);
            if (parsed.ec == std::errc::result_out_of_range || length > bodyLimit(request.method, request.path)) {
                fail(response, ErrorCode::payloadTooLarge);
                response.set_header("Connection", "close");
                return Action::Handled;
            }
            if (parsed.ec != std::errc{} || parsed.ptr != raw.data() + raw.size()) {
                fail(response, ErrorCode::invalidArgument);
                return Action::Handled;
            }
        }
        if (request.get_header_value_count("Content-Encoding") > 1 ||
            (request.has_header("Content-Encoding") && lower(request.get_header_value("Content-Encoding")) != "identity")) {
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
