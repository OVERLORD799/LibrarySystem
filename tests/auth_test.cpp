#include "auth/password_hasher.hpp"
#include <sodium.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <future>
#include <iostream>
#include <stdexcept>

using namespace library;
using namespace library::auth;
using namespace std::chrono_literals;
namespace {
int assertions = 0;
void check(bool ok, const char* context) {
    if (!ok) { throw std::runtime_error(context); }
    ++assertions;
}
template<class T> bool failed(const Result<T>& result, ErrorCode expected) {
    const auto* error = std::get_if<Failure>(&result);
    return error && error->code == expected;
}
std::string example() {
    return "  书架!#中/文" + std::to_string(randombytes_random()) + "  ";
}
void passwordTests() {
    PasswordHasher hasher;
    const auto input = example();
    const auto first = std::get<PasswordHash>(hasher.hash(input));
    const auto second = std::get<PasswordHash>(hasher.hash(input));
    check(hasher.validEncoding(first) && first.encoded.size() <= 255, "encoded size");
    check(first.encoded != second.encoded, "independent salts");
    check(std::get<bool>(hasher.verify(input, first)), "matching Unicode input");
    check(std::get<bool>(hasher.verify(input, second)), "matching independent hash");
    check(!std::get<bool>(hasher.verify(input.substr(2), first)), "no trimming");
    check(!std::get<bool>(hasher.verify(input + "x", first)), "wrong input");
    check(!std::get<bool>(hasher.verify({}, first)), "empty verify");
    check(failed(hasher.hash({}), ErrorCode::invalidArgument), "empty hash");
    for (const auto& invalid : {std::string{}, std::string("invalid"), first.encoded.substr(0, 25),
                                first.encoded + '\0', std::string(256, 'a')}) {
        check(!hasher.validEncoding({invalid}) && !std::get<bool>(hasher.verify(input, {invalid})),
              "malformed encoding");
    }
    // 用与正式构建相同的 DLL、成本、盐和验证 API 计时，不含网络与 SQL 开销。
    std::array<double, 7> elapsed{};
    for (auto& ms : elapsed) {
        const auto start = std::chrono::steady_clock::now();
        check(std::get<bool>(hasher.verify(input, first)), "timed verification");
        ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    }
    std::sort(elapsed.begin(), elapsed.end());
    std::cout << "libsodium " << sodium_version_string() << " Argon2id ops="
              << crypto_pwhash_OPSLIMIT_MODERATE << " memoryMiB="
              << crypto_pwhash_MEMLIMIT_MODERATE / 1024 / 1024 << " encodedBytes=" << first.encoded.size()
              << " verify_ms n=7 min=" << elapsed.front() << " median=" << elapsed[3]
              << " max=" << elapsed.back() << '\n';
}
void registryTests() {
    SessionRegistry sessions;
    const Principal admin{1, Role::admin, std::nullopt}, reader{2, Role::reader, 1};
    const Instant start{100000ms};
    const auto issue = [&](const Principal& user) {
        return std::get<Session>(sessions.issue(user, "version1", start)).accessToken;
    };
    const auto first = issue(admin), second = issue(admin), third = issue(reader);
    check(first != second && first.size() == 43, "opaque random key");
    const auto current = std::get<SessionState>(sessions.lookup(first, start));
    check(current.issuedAt == start && current.expiresAt == start + 2h, "issued time");
    check(failed(sessions.lookup("unissued", start), ErrorCode::unauthenticated), "unknown");
    check(std::get<SessionState>(sessions.lookup(first, start + 2h - 1ms)).expiresAt == start + 2h,
          "one millisecond before deadline");
    check(failed(sessions.lookup(first, start + 2h), ErrorCode::unauthenticated), "exact deadline");
    check(failed(sessions.lookup(second, start + 2h + 1ms), ErrorCode::unauthenticated), "late");
    check(sessions.purgeExpired(start + 2h) == 1 && sessions.purgeExpired(start + 2h) == 0, "cleanup");
    check(failed(sessions.lookup(third, start), ErrorCode::unauthenticated), "purged");
    const auto a = issue(admin), b = issue(admin), c = issue(reader);
    sessions.revokeAccount(1);
    check(failed(sessions.lookup(a, start), ErrorCode::unauthenticated) &&
          failed(sessions.lookup(b, start), ErrorCode::unauthenticated), "multi-session revocation");
    check(std::get<SessionState>(sessions.lookup(c, start)).principal.readerId == 1, "other account");
    check(std::holds_alternative<Done>(sessions.revoke(c)), "revoke");
    check(failed(sessions.revoke(c), ErrorCode::unauthenticated), "duplicate revoke");
    const auto old = issue(reader);
    const auto fresh = std::get<Session>(sessions.issue(reader, "version2", start)).accessToken;
    sessions.revokeAccount(2, "version1");
    check(failed(sessions.lookup(old, start), ErrorCode::unauthenticated) &&
          std::holds_alternative<Done>(sessions.revokeActive(fresh, start)), "post-commit login survives");
    std::vector<std::future<bool>> jobs;
    for (int i = 0; i < 8; ++i) {
        jobs.push_back(std::async(std::launch::async, [&] {
            for (int n = 0; n < 100; ++n) {
                const auto key = issue(reader);
                if (!std::holds_alternative<SessionState>(sessions.lookup(key, start)) ||
                    !std::holds_alternative<Done>(sessions.revoke(key)) ||
                    !failed(sessions.lookup(key, start), ErrorCode::unauthenticated)) { return false; }
            }
            return true;
        }));
    }
    for (auto& job : jobs) { check(job.get(), "concurrent issue and revoke"); }
    check(sessions.purgeExpired(start + 3h) == 0, "no leaks");
    std::cout << "registry 8 threads x 100 cycles, +7199999/+7200000/+7200001 ms\n";
}

class MemoryStore final : public IAuthStore {
public:
    AccountRecord account{{1, Role::admin, std::nullopt}, "demo.admin", "v1", false, std::nullopt};
    bool offline = false, deleted = false;
    std::function<void()> onRead;
    Result<AccountRecord> findByLogin(const std::string& name) override {
        if (offline) { return Failure{ErrorCode::databaseUnavailable}; }
        if (deleted || name != account.loginName) { return Failure{ErrorCode::notFound}; }
        return account;
    }
    Result<AccountRecord> findById(Id id) override {
        if (onRead) { onRead(); }
        if (id != account.principal.accountId) { return Failure{ErrorCode::notFound}; }
        return findByLogin(account.loginName);
    }
    Result<bool> enablePresetIfUnset(Id id, const PasswordHash& hash) override {
        if (id != account.principal.accountId || account.passwordHash || account.isEnabled) { return false; }
        account.passwordHash = hash;
        account.isEnabled = true;
        return true;
    }
    Result<bool> enableSampleIfUnset(Id, const PasswordHash&) override { return false; }
};
void serviceTests() {
    MemoryStore store;
    PasswordHasher hasher;
    SessionRegistry sessions;
    Instant now{100000ms};
    AuthService service(store, sessions, hasher, [&] { return now; });
    auto& account = store.account;
    Credentials input{account.loginName, example()};
    check(failed(service.login(input), ErrorCode::accountDisabled), "disabled");
    check(failed(service.initializePreset({"other", input.password}), ErrorCode::forbidden), "preset only");
    check(std::get<bool>(service.initializePreset(input)), "first initialization");
    check(!std::get<bool>(service.initializePreset(input)), "repeat initialization");
    check(failed(service.login({"unknown", input.password}), ErrorCode::badCredentials), "missing");
    check(failed(service.login({input.loginName, example() + "?"}), ErrorCode::badCredentials), "password mismatch");
    check(failed(service.login({" ", input.password}), ErrorCode::invalidArgument), "blank login");
    const auto login = [&] { return std::get<Session>(service.login(input)); };
    auto admin = login();
    check(admin.principal.role == Role::admin && !admin.principal.readerId, "admin");
    const auto offline = login();
    store.offline = true;
    check(failed(service.login(input), ErrorCode::databaseUnavailable) &&
          failed(service.authenticate(offline.accessToken), ErrorCode::databaseUnavailable),
          "offline protected requests fail closed");
    store.onRead = [] { throw std::runtime_error("logout touched store"); };
    std::vector<std::future<Result<Done>>> attempts;
    for (int i = 0; i < 8; ++i) {
        attempts.push_back(std::async(std::launch::async, [&] { return service.logout(offline.accessToken); }));
    }
    int successes = 0;
    for (auto& attempt : attempts) {
        const auto result = attempt.get();
        if (std::holds_alternative<Done>(result)) { ++successes; }
        else { check(failed(result, ErrorCode::unauthenticated), "already revoked"); }
    }
    check(successes == 1, "logout atomically consumes a live token");
    store.onRead = {};
    store.offline = false;
    check(failed(service.authenticate(offline.accessToken), ErrorCode::unauthenticated), "no revival");
    account.isEnabled = false;
    check(failed(service.authenticate(admin.accessToken), ErrorCode::unauthenticated), "disabled after login");
    account.isEnabled = true;
    check(failed(service.authenticate(admin.accessToken), ErrorCode::unauthenticated), "cannot restore");
    const auto deleted = login();
    store.deleted = true;
    check(failed(service.authenticate(deleted.accessToken), ErrorCode::unauthenticated), "deleted after login");
    store.deleted = false;
    account.principal = {2, Role::reader, std::nullopt};
    account.loginName = input.loginName = "0001";
    check(failed(service.login(input), ErrorCode::badCredentials), "bad reader binding");
    account.principal.readerId = 1;
    auto user = login();
    check(user.principal.role == Role::reader && user.principal.readerId == 1, "reader");
    account.version = "v2";
    check(failed(service.authenticate(user.accessToken), ErrorCode::unauthenticated), "version changed");
    store.onRead = [&] { account.version = "v3"; };
    check(failed(service.login(input), ErrorCode::badCredentials), "changed during verification");
    store.onRead = {};
    const auto one = login(), two = login();
    std::promise<void> arrived, allow;
    auto gate = allow.get_future();
    store.onRead = [&] { arrived.set_value(); gate.wait(); };
    auto concurrent = std::async(std::launch::async, [&] { return service.authenticate(one.accessToken); });
    arrived.get_future().wait();
    // 若查库时占住了会话锁，此处就无法在放行查库前完成撤销。
    service.invalidateAccount(2);
    allow.set_value();
    check(failed(concurrent.get(), ErrorCode::unauthenticated), "revocation during lookup");
    store.onRead = {};
    check(failed(service.authenticate(two.accessToken), ErrorCode::unauthenticated), "revoke account");
    user = login();
    now += 2h - 1ms;
    check(std::holds_alternative<Principal>(service.authenticate(user.accessToken)), "service before expiry");
    now += 1ms;
    check(failed(service.logout(user.accessToken), ErrorCode::unauthenticated), "service at expiry");
}
}  // namespace
int main(int argc, char** argv) {
    try {
        if (argc != 2) { return 2; }
        const std::string group(argv[1]);
        if (group == "password") { passwordTests(); }
        else if (group == "sessions") { registryTests(); }
        else if (group == "service") { serviceTests(); }
        else { return 2; }
        std::cout << group << " PASS assertions=" << assertions << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL at assertion " << assertions + 1 << " (" << error.what() << ")\n";
        return 1;
    }
}
