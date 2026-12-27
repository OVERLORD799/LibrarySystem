#pragma once
#include "auth/contracts.hpp"
#include "infra/http.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <functional>
#include <initializer_list>
#include <string_view>

namespace library::http {
using Json = nlohmann::json;
using Request = httplib::Request;
using Response = httplib::Response;
enum class Permission { admin, reader, catalog };
using Endpoint = std::function<void(const Principal&, const Request&, const Json&, Response&)>;
using Fields = std::initializer_list<std::string_view>;

// 路径用 cpp-httplib 的 :bookId 形式。回调只在有效身份、角色、查询和顶层对象检查后执行。
void route(httplib::Server&, auth::AuthService&, const std::string& method, const std::string& path,
           Permission, bool hasBody, Fields allowedQuery, Endpoint);
[[noreturn]] inline void invalid() { throw Failure{ErrorCode::invalidArgument}; }
Json parseObject(const std::string& body);
void fields(const Json&, Fields required, Fields optional = {});
int positive(const Json&, int maximum = 2147483647);
std::string string(const Json&);
bool boolean(const Json&);
Id pathId(const Request&, const std::string& key);
std::optional<Id> optionalId(const Request&, const std::string& key);
std::optional<bool> optionalBool(const Request&, const std::string& key);
std::optional<std::string> keyword(const Request&);
PageRequest paging(const Request&);
std::string utcText(Instant);
void send(Response&, const Json&, int status = 200);
void respond(Response&, const Result<Done>&);
template<class T, class Encode>
void respond(Response& response, const Result<T>& result, Encode encode, int status = 200) {
    if (const auto* error = std::get_if<Failure>(&result)) { return fail(response, *error); }
    send(response, encode(std::get<T>(result)), status);
}
template<class T, class Encode>
Json page(const Page<T>& value, Encode encode) {
    auto items = Json::array();
    for (const auto& row : value.items) { items.push_back(encode(row)); }
    return {{"page", value.paging.page}, {"pageSize", value.paging.pageSize},
            {"total", value.total}, {"items", std::move(items)}};
}
}  // namespace library::http
