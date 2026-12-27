#include "health/health_handler.hpp"
#include "health/health_service.hpp"
#include "auth/contracts.hpp"
#include "infra/http.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>

namespace library {
void HealthHandler::registerRoutes(httplib::Server& server) const {
    server.Get("/api/health", [this](const httplib::Request& request, httplib::Response& response) {
        if (!request.body.empty() || !request.params.empty()) {
            return http::fail(response, ErrorCode::invalidArgument);
        }
        // 匿名探测保留原协议。桌面工作区携带身份时也检查令牌，不返回任何账户资料。
        bool ready = true;
        if (request.has_header("Authorization")) {
            const auto result = auth_.authenticate(http::bearer(request));
            if (const auto* error = std::get_if<Failure>(&result)) {
                if (error->code != ErrorCode::databaseUnavailable) { return http::fail(response, error->code); }
                ready = false;
            }
        }
        ready = ready && service_.check() == HealthStatus::ready;
        response.status = ready ? 200 : 503;
        nlohmann::json body = {{"status", ready ? "ok" : "degraded"},
                               {"database", ready ? "up" : "down"}};
        if (!ready) {
            body["error"] = {{"code", "DB_UNAVAILABLE"}, {"message", "数据库暂不可用"}};
        }
        response.set_content(body.dump(), "application/json; charset=utf-8");
    });
}
}  // namespace library
