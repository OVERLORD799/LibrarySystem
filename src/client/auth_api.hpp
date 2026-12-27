#pragma once
#include "api_client.hpp"
#include "session_context.hpp"
#include <variant>

namespace desktop {
enum class ApiStatus { ok, invalid, unauthorized, forbidden, tooLarge, database, offline, timeout, server, protocol };
using LoginResult = std::variant<UserSession, ApiStatus>;

class AuthApi {
public:
    using Completed = std::function<void(ApiStatus)>;
    explicit AuthApi(ApiClient& client) : client_(client) {}
    void login(const QString& name, const QString& password, std::function<void(LoginResult)>);
    void logout(const QByteArray& bearer, Completed);
    void health(const QByteArray& bearer, Completed);
private:
    ApiClient& client_;
};
}  // namespace desktop
