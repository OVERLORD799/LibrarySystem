#pragma once
#include "library/domain.hpp"
#include "infra/body_limits.hpp"
#include <string>

namespace httplib { class Server; struct Request; struct Response; }
namespace library::http {
void configure(httplib::Server&);
void fail(httplib::Response&, ErrorCode);
void fail(httplib::Response&, const Failure&);
std::string bearer(const httplib::Request&);
bool isJson(const httplib::Request&);
}  // namespace library::http
