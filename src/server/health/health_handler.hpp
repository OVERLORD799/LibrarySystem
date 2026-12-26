#pragma once

namespace httplib { class Server; }
namespace library {
class HealthService;
class HealthHandler {
public:
    explicit HealthHandler(const HealthService& service) : service_(service) {}
    void registerRoutes(httplib::Server& server) const;
private:
    const HealthService& service_;
};
}  // namespace library
