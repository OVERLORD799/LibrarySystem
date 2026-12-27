#pragma once
#include "loans/contracts.hpp"

namespace httplib { class Server; }
namespace library::auth { class AuthService; }
namespace library::loans {
class LoanHandler {
public:
    LoanHandler(LoanService& service, auth::AuthService& auth) : service_(service), auth_(auth) {}
    void registerRoutes(httplib::Server&) const;
private:
    LoanService& service_;
    auth::AuthService& auth_;
};
}  // namespace library::loans
