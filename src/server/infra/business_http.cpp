#include "infra/business_http.hpp"
#include "library/validation.hpp"
#include <algorithm>
#include <charconv>
#include <cstdio>
#include <cctype>
#include <ctime>
#include <stdexcept>
#include <unordered_set>

namespace library::http {
namespace {
int decimal(const std::string& value) {
    int parsed{};
    const auto end = value.data() + value.size();
    const auto result = std::from_chars(value.data(), end, parsed);
    if (result.ec != std::errc{} || result.ptr != end || parsed <= 0) { invalid(); }
    return parsed;
}
void validateQuery(const Request& request, const std::vector<std::string>& allowed) {
    const auto start = request.target.find('?');
    if (start == std::string::npos) {
        if (!request.params.empty()) { invalid(); }
        return;
    }
    // 同名同值在某些解析器中会被折叠，核对原始参数个数，拒绝残缺的 % 转义和空项。
    const auto query = std::string_view(request.target).substr(start + 1);
    if (query.empty()) { invalid(); }
    std::size_t count = 1;
    for (std::size_t i = 0; i < query.size(); ++i) {
        if (query[i] == '&') { ++count; }
        if (query[i] != '%') { continue; }
        if (i + 2 >= query.size() ||
            !std::isxdigit(static_cast<unsigned char>(query[i + 1])) ||
            !std::isxdigit(static_cast<unsigned char>(query[i + 2]))) { invalid(); }
        i += 2;
    }
    if (count != request.params.size()) { invalid(); }
    std::unordered_set<std::string> seen;
    for (const auto& [key, value] : request.params) {
        if (std::find(allowed.begin(), allowed.end(), key) == allowed.end() ||
            !seen.insert(key).second || value.empty() || !inspectText(value)) { invalid(); }
    }
}
}  // namespace

void route(httplib::Server& server, auth::AuthService& auth, const std::string& method,
           const std::string& path, Permission permission, bool hasBody, Fields allowedQuery, Endpoint endpoint) {
    std::vector<std::string> allowed(allowedQuery.begin(), allowedQuery.end());
    auto handler = [&auth, permission, hasBody, allowed = std::move(allowed), endpoint = std::move(endpoint)]
                   (const Request& request, Response& response) {
        if (request.body.size() > bodyLimit(request.method, request.path)) {
            return fail(response, ErrorCode::payloadTooLarge);
        }
        if (hasBody && !isJson(request)) { return fail(response, ErrorCode::unsupportedMediaType); }
        const auto user = auth.authenticate(bearer(request));
        if (const auto* error = std::get_if<Failure>(&user)) { return fail(response, *error); }
        const auto& actor = std::get<Principal>(user);
        if ((permission == Permission::admin && !isAdmin(actor)) ||
            (permission == Permission::reader && !isReader(actor))) { return fail(response, ErrorCode::forbidden); }
        try {
            validateQuery(request, allowed);
            if (!hasBody && !request.body.empty()) { invalid(); }
            const auto body = hasBody ? parseObject(request.body) : Json{};
            endpoint(actor, request, body, response);
        } catch (const Failure& error) {
            fail(response, error);
        }
    };
    if (method == "GET") { server.Get(path, std::move(handler)); }
    else if (method == "POST") { server.Post(path, std::move(handler)); }
    else if (method == "PUT") { server.Put(path, std::move(handler)); }
    else if (method == "DELETE") { server.Delete(path, std::move(handler)); }
    else { throw std::invalid_argument("Unsupported business route"); }
}

std::string utcText(Instant instant) {
    const auto seconds = std::chrono::floor<std::chrono::seconds>(instant);
    const auto value = std::chrono::system_clock::to_time_t(seconds);
    std::tm utc{};
    if (gmtime_s(&utc, &value)) { throw std::runtime_error("Invalid session clock"); }
    char formatted[32]{};
    std::snprintf(formatted, sizeof(formatted), "%04d-%02d-%02dT%02d:%02d:%02d.%03dZ",
        utc.tm_year + 1900, utc.tm_mon + 1, utc.tm_mday, utc.tm_hour, utc.tm_min, utc.tm_sec,
        static_cast<int>((instant - seconds).count()));
    return formatted;
}

Json parseObject(const std::string& body) {
    if (body.find('\0') != std::string::npos) { invalid(); }
    std::vector<std::unordered_set<std::string>> names;
    const auto check = [&names](int depth, Json::parse_event_t event, Json& value) {
        if (depth > 6) { invalid(); }
        if (event == Json::parse_event_t::object_start) { names.emplace_back(); }
        if (event == Json::parse_event_t::key &&
            (names.empty() || !names.back().insert(value.get<std::string>()).second)) { invalid(); }
        if (event == Json::parse_event_t::object_end) { names.pop_back(); }
        return true;
    };
    auto result = Json::parse(body, check, false);
    if (!result.is_object()) { invalid(); }
    return result;
}
void fields(const Json& body, Fields required, Fields optional) {
    if (!body.is_object()) { invalid(); }
    for (const auto name : required) { if (!body.contains(name)) { invalid(); } }
    for (const auto& field : body.items()) {
        if (std::find(required.begin(), required.end(), field.key()) == required.end() &&
            std::find(optional.begin(), optional.end(), field.key()) == optional.end()) { invalid(); }
    }
}
int positive(const Json& value, int maximum) {
    // 严格拒绝浮点；先按原整数类型核对边界才缩窄。
    if (!value.is_number_integer() || (!value.is_number_unsigned() && value.get<std::int64_t>() < 1)) { invalid(); }
    const auto number = value.get<std::uint64_t>();
    if (number == 0 || number > static_cast<std::uint64_t>(maximum)) { invalid(); }
    return static_cast<int>(number);
}
std::string string(const Json& value) {
    if (!value.is_string()) { invalid(); }
    return value.get<std::string>();
}
bool boolean(const Json& value) {
    if (!value.is_boolean()) { invalid(); }
    return value.get<bool>();
}
Id pathId(const Request& request, const std::string& key) {
    const auto found = request.path_params.find(key);
    if (found == request.path_params.end()) { invalid(); }
    return decimal(found->second);
}
std::optional<Id> optionalId(const Request& request, const std::string& key) {
    if (!request.has_param(key)) { return std::nullopt; }
    return decimal(request.get_param_value(key));
}
std::optional<bool> optionalBool(const Request& request, const std::string& key) {
    if (!request.has_param(key)) { return std::nullopt; }
    const auto value = request.get_param_value(key);
    if (value == "true") { return true; }
    if (value == "false") { return false; }
    invalid();
}
std::optional<std::string> keyword(const Request& request) {
    if (!request.has_param("keyword")) { return std::nullopt; }
    const auto value = request.get_param_value("keyword");
    const auto info = inspectText(value);
    if (!info || !validText(info->trimmed, 200)) { invalid(); }
    return std::string(info->trimmed);
}
PageRequest paging(const Request& request) {
    PageRequest page{optionalId(request, "page").value_or(1), optionalId(request, "pageSize").value_or(20)};
    if (!validPage(page)) { invalid(); }
    return page;
}
void send(Response& response, const Json& body, int status) {
    response.status = status;
    response.set_content(body.dump(), "application/json; charset=utf-8");
}
void respond(Response& response, const Result<Done>& result) {
    if (const auto* error = std::get_if<Failure>(&result)) { return fail(response, *error); }
    send(response, {{"ok", true}});
}
}  // namespace library::http
