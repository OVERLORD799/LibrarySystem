#include "auth/contracts.hpp"
#include "auth/password_hasher.hpp"
#include <windows.h>
#include <algorithm>
#include <array>

namespace library::auth {
namespace {
bool validLogin(const std::string& name) {
    if (name.empty() || name.size() > 4 * 64 || name.find('\0') != std::string::npos) { return false; }
    // nvarchar(64) 以 UTF-16 码元计长。只检查名称是否全空白，不修改密码。
    std::array<wchar_t, 64> text{};
    std::array<WORD, 64> classes{};
    const auto count = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, name.data(),
                                             static_cast<int>(name.size()), text.data(), 64);
    if (!count || !GetStringTypeW(CT_CTYPE1, text.data(), count, classes.data())) { return false; }
    for (int i = 0; i < count; ++i) {
        if (!(classes[i] & C1_SPACE) && text[i] != 0xfeff) { return true; }
    }
    return false;
}
bool validIdentity(const AccountRecord& account) {
    const auto& principal = account.principal;
    return principal.accountId > 0 && !account.version.empty() &&
        ((principal.role == Role::admin && !principal.readerId) ||
         (principal.role == Role::reader && principal.readerId.value_or(0) > 0));
}
bool sameIdentity(const Principal& a, const Principal& b) {
    return a.accountId == b.accountId && a.role == b.role && a.readerId == b.readerId;
}
}  // namespace

AuthService::AuthService(IAuthStore& store, SessionRegistry& sessions,
                         const PasswordHasher& passwords, Clock clock)
    : store_(store), sessions_(sessions), passwords_(passwords), now_(std::move(clock)) {}

Result<Session> AuthService::login(const Credentials& credentials) {
    if (!validLogin(credentials.loginName) || credentials.password.empty()) {
        return Failure{ErrorCode::invalidArgument};
    }
    const auto first = store_.findByLogin(credentials.loginName);
    if (const auto* error = std::get_if<Failure>(&first); error && error->code != ErrorCode::notFound) {
        return *error;
    }
    const auto* account = std::get_if<AccountRecord>(&first);
    if (!account || !account->isEnabled || !validIdentity(*account) ||
        account->loginName != credentials.loginName || !account->passwordHash ||
        !passwords_.validEncoding(*account->passwordHash)) {
        const auto dummy = passwords_.verifyDummy(credentials.password);
        if (const auto* error = std::get_if<Failure>(&dummy)) { return *error; }
        return Failure{account && !account->isEnabled ? ErrorCode::accountDisabled
                                                      : ErrorCode::badCredentials};
    }
    const auto verified = passwords_.verify(credentials.password, *account->passwordHash);
    if (const auto* error = std::get_if<Failure>(&verified)) { return *error; }
    if (!std::get<bool>(verified)) { return Failure{ErrorCode::badCredentials}; }

    // 密码计算期间不占用 SQL 连接或会话锁。重新读取版本，不能给变更后的账户签发旧身份。
    const auto confirm = store_.findById(account->principal.accountId);
    if (const auto* error = std::get_if<Failure>(&confirm)) {
        return error->code == ErrorCode::notFound ? Failure{ErrorCode::badCredentials} : *error;
    }
    const auto& current = std::get<AccountRecord>(confirm);
    if (!current.isEnabled || !sameIdentity(account->principal, current.principal) ||
        current.version != account->version || current.loginName != account->loginName) {
        return Failure{ErrorCode::badCredentials};
    }
    auto result = sessions_.issue(current.principal, current.version, now_());
    if (auto* session = std::get_if<Session>(&result)) {
        const auto checked = authenticate(session->accessToken);
        if (const auto* error = std::get_if<Failure>(&checked)) {
            sessions_.revoke(session->accessToken);
            return *error;
        }
    }
    return result;
}

Result<Principal> AuthService::authenticate(const std::string& token) {
    const auto cached = sessions_.lookup(token, now_());
    if (const auto* error = std::get_if<Failure>(&cached)) { return *error; }
    const auto& state = std::get<SessionState>(cached);
    const auto result = store_.findById(state.principal.accountId);
    if (const auto* error = std::get_if<Failure>(&result); error && error->code != ErrorCode::notFound) {
        return *error;  // 无法复核时拒绝请求，临时故障不等于账户已删除。
    }
    const auto* account = std::get_if<AccountRecord>(&result);
    if (!account || !account->isEnabled || !validIdentity(*account) ||
        account->version != state.accountVersion || !sameIdentity(account->principal, state.principal)) {
        // 版本不符时只删旧令牌，避免误删并发重新登录签发的新版本会话。
        sessions_.revoke(token);
        return Failure{ErrorCode::unauthenticated};
    }
    const auto latest = sessions_.lookup(token, now_());
    const auto* active = std::get_if<SessionState>(&latest);
    if (!active || state.issuedAt != active->issuedAt || active->accountVersion != state.accountVersion ||
        !sameIdentity(active->principal, state.principal)) { return Failure{ErrorCode::unauthenticated}; }
    auto verified = state.principal;
    verified.accountVersion = state.accountVersion;
    return verified;
}

Result<Done> AuthService::logout(const std::string& token) {
    // 撤销只收回当前令牌，不授予业务访问。账户库离线也不能阻止退出。
    return sessions_.revokeActive(token, now_());
}
void AuthService::invalidateAccount(Id accountId, const std::string& version) {
    sessions_.revokeAccount(accountId, version);
}

Result<PasswordHash> AuthService::hashInitialPassword(const std::string& password) {
    return passwords_.hash(password);
}
Result<bool> AuthService::initializePreset(const Credentials& input) {
    if (input.loginName != "demo.admin") { return Failure{ErrorCode::forbidden}; }
    return initialize(input, Role::admin);
}
Result<bool> AuthService::initializeSample(const Credentials& input) {
    if (input.loginName != "0001" && input.loginName != "读者乙") { return Failure{ErrorCode::forbidden}; }
    return initialize(input, Role::reader);
}
Result<bool> AuthService::initialize(const Credentials& input, Role expected) {
    if (input.password.empty()) { return Failure{ErrorCode::invalidArgument}; }
    const auto found = store_.findByLogin(input.loginName);
    if (const auto* error = std::get_if<Failure>(&found)) { return *error; }
    const auto& account = std::get<AccountRecord>(found);
    if (!validIdentity(account) || account.principal.role != expected || account.loginName != input.loginName) {
        return Failure{ErrorCode::forbidden};
    }
    if (account.isEnabled || account.passwordHash) { return false; }
    const auto hashed = hashInitialPassword(input.password);
    if (const auto* error = std::get_if<Failure>(&hashed)) { return *error; }
    const auto id = account.principal.accountId;
    const auto& hash = std::get<PasswordHash>(hashed);
    return expected == Role::admin ? store_.enablePresetIfUnset(id, hash)
                                   : store_.enableSampleIfUnset(id, hash);
}
}  // namespace library::auth
