#include "auth/contracts.hpp"
#include "auth/password_hasher.hpp"
#include <sodium.h>
#include <array>

namespace library::auth {
namespace {
std::string createToken() {
    std::array<unsigned char, 32> bytes{};
    constexpr int variant = sodium_base64_VARIANT_URLSAFE_NO_PADDING;
    std::array<char, sodium_base64_ENCODED_LEN(32, variant)> encoded{};
    randombytes_buf(bytes.data(), bytes.size());
    sodium_bin2base64(encoded.data(), encoded.size(), bytes.data(), bytes.size(), variant);
    sodium_memzero(bytes.data(), bytes.size());
    std::string result(encoded.data());
    sodium_memzero(encoded.data(), encoded.size());
    return result;
}
}  // namespace

Instant utcNow() {
    return std::chrono::time_point_cast<std::chrono::milliseconds>(std::chrono::system_clock::now());
}
SessionRegistry::SessionRegistry() { ensureSodium(); }

Result<Session> SessionRegistry::issue(const Principal& user, const std::string& version, Instant now) {
    const auto expires = now + lifetime;
    for (int attempt = 0; attempt < 3; ++attempt) {
        auto key = createToken();
        std::lock_guard lock(mutex_);
        purgeLocked(now);
        if (active_.emplace(key, SessionState{user, version, now, expires}).second) {
            return Session{user, std::move(key), expires};
        }
    }
    return Failure{ErrorCode::internalError};
}
Result<SessionState> SessionRegistry::lookup(const std::string& token, Instant now) {
    std::lock_guard lock(mutex_);
    const auto it = active_.find(token);
    if (it == active_.end()) { return Failure{ErrorCode::unauthenticated}; }
    if (now >= it->second.expiresAt) {
        active_.erase(it);
        return Failure{ErrorCode::unauthenticated};
    }
    return it->second;
}
Result<Done> SessionRegistry::revoke(const std::string& token) {
    std::lock_guard lock(mutex_);
    if (!active_.erase(token)) { return Failure{ErrorCode::unauthenticated}; }
    return Done{};
}
Result<Done> SessionRegistry::revokeActive(const std::string& token, Instant now) {
    std::lock_guard lock(mutex_);
    const auto it = active_.find(token);
    if (it == active_.end()) { return Failure{ErrorCode::unauthenticated}; }
    const bool expired = now >= it->second.expiresAt;
    active_.erase(it);
    if (expired) { return Failure{ErrorCode::unauthenticated}; }
    return Done{};
}
void SessionRegistry::revokeAccount(Id accountId, const std::string& version) {
    std::lock_guard lock(mutex_);
    for (auto it = active_.begin(); it != active_.end();) {
        if (it->second.principal.accountId == accountId &&
            (version.empty() || version == it->second.accountVersion)) { it = active_.erase(it); }
        else { ++it; }
    }
}
std::size_t SessionRegistry::purgeExpired(Instant now) {
    std::lock_guard lock(mutex_);
    return purgeLocked(now);
}
std::size_t SessionRegistry::purgeLocked(Instant now) {
    const auto before = active_.size();
    for (auto it = active_.begin(); it != active_.end();) {
        if (now >= it->second.expiresAt) { it = active_.erase(it); }
        else { ++it; }
    }
    return before - active_.size();
}
}  // namespace library::auth
