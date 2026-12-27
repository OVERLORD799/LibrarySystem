#pragma once
#include "readers/contracts.hpp"

namespace httplib { class Server; }
namespace library::readers {
class ReaderHandler final {
public:
    ReaderHandler(ReaderService& service, auth::AuthService& auth) : service_(service), auth_(auth) {}
    void registerRoutes(httplib::Server&) const;
private:
    ReaderService& service_;
    auth::AuthService& auth_;
};
}  // namespace library::readers
