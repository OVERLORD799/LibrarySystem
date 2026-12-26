#pragma once
#include "library/domain.hpp"

namespace library::auth {
struct Credentials { std::string loginName, password; };
struct AccountRecord {
    Principal principal;
    bool isEnabled;
    std::optional<std::string> passwordHash;
};
struct Session { Principal principal; std::string accessToken; Instant expiresAt; };

class IAuthStore {
public:
    virtual ~IAuthStore() = default;
    virtual Result<AccountRecord> findByLogin(const std::string& loginName) = 0;
    virtual Result<AccountRecord> findById(Id accountId) = 0;
};

class SessionRegistry;
class AuthService {
public:
    AuthService(IAuthStore& store, SessionRegistry& sessions);
    Result<Session> login(const Credentials& credentials);
    Result<Principal> authenticate(const std::string& token);
    Result<Done> logout(const std::string& token);
private:
    IAuthStore& store_;
    SessionRegistry& sessions_;
};
class AuthHandler;
class SqlAuthStore;
}  // namespace library::auth
