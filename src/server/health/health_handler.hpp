#pragma once

namespace httplib { class Server; }
namespace library {
namespace auth { class AuthService; }
class HealthService;
class HealthHandler {
public:
    HealthHandler(const HealthService& service, auth::AuthService& auth)
        : service_(service), auth_(auth) {}
    void registerRoutes(httplib::Server& server) const;
private:
    const HealthService& service_;
    auth::AuthService& auth_;
};
}  // namespace library
