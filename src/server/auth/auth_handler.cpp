#include "auth/auth_handler.hpp"
#include "auth/contracts.hpp"
#include "infra/business_http.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <stdexcept>

namespace library::auth {
namespace {
using Json = nlohmann::json;
bool parseCredentials(const std::string& body, Credentials& input) {
    if (body.find('\0') != std::string::npos) { return false; }
    int fields = 0;
    // 只允许一个扁平对象。避免字典解析时同名字段的后值静默覆盖前值。
    const auto check = [&fields](int depth, Json::parse_event_t event, Json&) {
        if (depth > 1 || event == Json::parse_event_t::array_start ||
            (depth && event == Json::parse_event_t::object_start)) {
            throw std::invalid_argument("Nested login data");
        }
        if (event == Json::parse_event_t::key) { ++fields; }
        return true;
    };
    try {
        auto json = Json::parse(body, check, false);
        if (!json.is_object() || fields != 2 || !json.contains("loginName") ||
            !json.contains("password") || !json["loginName"].is_string() ||
            !json["password"].is_string()) { return false; }
        json["loginName"].get_ref<std::string&>().swap(input.loginName);
        json["password"].get_ref<std::string&>().swap(input.password);
        return true;
    } catch (const std::invalid_argument&) {
        return false;
    }
}
}  // namespace

void AuthHandler::registerRoutes(httplib::Server& server) const {
    server.Post("/api/auth/login", [this](const httplib::Request& req, httplib::Response& res) {
        login(req, res);
    });
    server.Post("/api/auth/logout", [this](const httplib::Request& req, httplib::Response& res) {
        logout(req, res);
    });
}
void AuthHandler::login(const httplib::Request& request, httplib::Response& response) const {
    if (!http::isJson(request)) { return http::fail(response, ErrorCode::unsupportedMediaType); }
    Credentials input;
    if (!request.params.empty() || !parseCredentials(request.body, input)) {
        return http::fail(response, ErrorCode::invalidArgument);
    }
    const auto result = service_.login(input);
    if (const auto* error = std::get_if<Failure>(&result)) { return http::fail(response, error->code); }
    const auto& session = std::get<Session>(result);
    const auto& user = session.principal;
    const Json data = {{"accessToken", session.accessToken}, {"tokenType", "Bearer"},
                       {"expiresAt", http::utcText(session.expiresAt)}, {"accountId", user.accountId},
                       {"role", user.role == Role::admin ? "ADMIN" : "READER"},
                       {"readerId", user.readerId ? Json(*user.readerId) : Json(nullptr)}};
    response.status = 200;
    response.set_content(data.dump(), "application/json; charset=utf-8");
}
void AuthHandler::logout(const httplib::Request& request, httplib::Response& response) const {
    if (!request.body.empty() || !request.params.empty()) {
        return http::fail(response, ErrorCode::invalidArgument);
    }
    const auto result = service_.logout(http::bearer(request));
    if (const auto* error = std::get_if<Failure>(&result)) { return http::fail(response, error->code); }
    response.status = 200;
    response.set_content(R"({"ok":true})", "application/json; charset=utf-8");
}
}  // namespace library::auth
