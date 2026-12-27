#pragma once
#include "library/domain.hpp"
#include <functional>
#include <mutex>
#include <unordered_map>

namespace library::auth {
struct Credentials {
    std::string loginName, password;
    ~Credentials();
};
struct PasswordHash { std::string encoded; };  // 仅内部使用，带算法、参数、盐和验证值。
struct AccountRecord {
    Principal principal;
    std::string loginName;
    std::string version;  // 不透明账户版本。禁用后立即重新启用也会变化。
    bool isEnabled;
    std::optional<PasswordHash> passwordHash;  // NULL 只适用于未设置凭据的禁用账户。
};
struct Session { Principal principal; std::string accessToken; Instant expiresAt; };
struct SessionState {
    Principal principal;
    std::string accountVersion;
    Instant issuedAt, expiresAt;
};
using Clock = std::function<Instant()>;
Instant utcNow();
class PasswordHasher;

class IAuthStore {
public:
    virtual ~IAuthStore() = default;
    virtual Result<AccountRecord> findByLogin(const std::string& loginName) = 0;
    virtual Result<AccountRecord> findById(Id accountId) = 0;
    // 仅本地预置 ADMIN 且禁用、无摘要时条件更新。false 表示未写，禁止覆盖重试。
    virtual Result<bool> enablePresetIfUnset(Id accountId, const PasswordHash&) = 0;
    // 仅供明确列出的独立环境的一次性本地样例准备。无 HTTP 入口。
    virtual Result<bool> enableSampleIfUnset(Id accountId, const PasswordHash&) = 0;
};

// 锁内复制状态，不向外暴露迭代器，不持锁执行 ODBC 或密码派生。
class SessionRegistry {
public:
    static constexpr auto lifetime = std::chrono::hours{2};
    SessionRegistry();
    Result<Session> issue(const Principal&, const std::string& version, Instant now);
    Result<SessionState> lookup(const std::string& token, Instant now);
    Result<Done> revoke(const std::string& token);
    Result<Done> revokeActive(const std::string& token, Instant now);
    void revokeAccount(Id accountId, const std::string& version = {});
    std::size_t purgeExpired(Instant now);
private:
    std::size_t purgeLocked(Instant now);
    std::mutex mutex_;
    std::unordered_map<std::string, SessionState> active_;
};

class AuthService {
public:
    AuthService(IAuthStore&, SessionRegistry&, const PasswordHasher&, Clock clock = utcNow);
    Result<Session> login(const Credentials& credentials);
    Result<Principal> authenticate(const std::string& token);
    Result<Done> logout(const std::string& token);
    // 内部操作，无公开注册或激活路由。
    Result<bool> initializePreset(const Credentials& localInput);
    Result<bool> initializeSample(const Credentials& localInput);
    Result<PasswordHash> hashInitialPassword(const std::string& password);
    void invalidateAccount(Id accountId, const std::string& version = {});
private:
    Result<bool> initialize(const Credentials&, Role expected);
    IAuthStore& store_;
    SessionRegistry& sessions_;
    const PasswordHasher& passwords_;
    Clock now_;
};
class AuthHandler;
class SqlAuthStore;
}  // namespace library::auth
