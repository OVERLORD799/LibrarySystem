#pragma once
#include "books/contracts.hpp"

namespace httplib { class Server; }
namespace library::auth { class AuthService; }
namespace library::books {
class BookHandler {
public:
    BookHandler(BookService& service, auth::AuthService& auth) : service_(service), auth_(auth) {}
    void registerRoutes(httplib::Server&) const;
private:
    BookService& service_;
    auth::AuthService& auth_;
};
}  // namespace library::books
