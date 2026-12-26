#include "health/health_handler.hpp"
#include "health/health_service.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>

namespace library {
void HealthHandler::registerRoutes(httplib::Server& server) const {
    server.Get("/api/health", [this](const httplib::Request&, httplib::Response& response) {
        const bool ready = service_.check() == HealthStatus::ready;
        response.status = ready ? 200 : 503;
        nlohmann::json body = {{"status", ready ? "ok" : "degraded"},
                               {"database", ready ? "up" : "down"}};
        if (!ready) {
            body["error"] = {{"code", "DB_UNAVAILABLE"}, {"message", "数据库暂不可用"}};
        }
        response.set_header("Cache-Control", "no-store");
        response.set_content(body.dump(), "application/json; charset=utf-8");
    });
}
}  // namespace library
