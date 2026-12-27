#pragma once
#include "library/domain.hpp"
#include <cstddef>
#include <string>

namespace httplib { class Server; struct Request; struct Response; }
namespace library::http {
inline constexpr std::size_t maxBody = 16384;
// 仅预留给将来的 POST /api/copies/batch。当前三个路由均不能使用此额度。
inline constexpr std::size_t maxBatchBody = 655360;
void configure(httplib::Server&);
void fail(httplib::Response&, ErrorCode);
std::string bearer(const httplib::Request&);
bool isJson(const httplib::Request&);
}  // namespace library::http
