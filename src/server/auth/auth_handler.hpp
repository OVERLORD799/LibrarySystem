#pragma once

namespace httplib { class Server; struct Request; struct Response; }
namespace library::auth {
class AuthService;
class AuthHandler {
public:
    explicit AuthHandler(AuthService& service) : service_(service) {}
    void registerRoutes(httplib::Server&) const;
private:
    void login(const httplib::Request&, httplib::Response&) const;
    void logout(const httplib::Request&, httplib::Response&) const;
    AuthService& service_;
};
}  // namespace library::auth
