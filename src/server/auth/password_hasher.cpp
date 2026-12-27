#include "auth/password_hasher.hpp"
#include <sodium.h>
#include <array>
#include <cerrno>
#include <stdexcept>

namespace library::auth {
namespace {
constexpr auto operations = crypto_pwhash_OPSLIMIT_MODERATE;
constexpr auto memory = crypto_pwhash_MEMLIMIT_MODERATE;
static_assert(crypto_pwhash_STRBYTES - 1 <= 255);
}  // namespace

void ensureSodium() {
    if (sodium_init() < 0) { throw std::runtime_error("Cannot initialize libsodium"); }
}
Credentials::~Credentials() {
    if (!password.empty()) { sodium_memzero(password.data(), password.size()); }
}
PasswordHasher::PasswordHasher() {
    ensureSodium();
    // 对查无账户、禁用等路径也做一次同成本验证，避免明显的快速拒绝。
    std::array<char, 32> random{};
    randombytes_buf(random.data(), random.size());
    auto result = hash({random.data(), random.size()});
    sodium_memzero(random.data(), random.size());
    if (!std::holds_alternative<PasswordHash>(result)) {
        throw std::runtime_error("Password hashing unavailable");
    }
    dummy_ = std::get<PasswordHash>(std::move(result));
}

Result<PasswordHash> PasswordHasher::hash(std::string_view input) const {
    if (input.empty() || input.size() > crypto_pwhash_PASSWD_MAX) {
        return Failure{ErrorCode::invalidArgument};
    }
    std::array<char, crypto_pwhash_STRBYTES> output{};
    if (crypto_pwhash_str_alg(output.data(), input.data(), input.size(), operations, memory,
                              crypto_pwhash_ALG_ARGON2ID13) != 0) {
        return Failure{ErrorCode::internalError};
    }
    PasswordHash result{output.data()};
    sodium_memzero(output.data(), output.size());
    if (!validEncoding(result)) { return Failure{ErrorCode::internalError}; }
    return result;
}

bool PasswordHasher::validEncoding(const PasswordHash& hash) const {
    const auto& text = hash.encoded;
    // 本版仅写入这一套成本。先由库解析并核对，拒绝异常参数后才分配验证内存。
    return text.size() < crypto_pwhash_STRBYTES && text.find('\0') == std::string::npos &&
        text.rfind(crypto_pwhash_argon2id_STRPREFIX, 0) == 0 &&
        crypto_pwhash_str_needs_rehash(text.c_str(), operations, memory) == 0;
}
Result<bool> PasswordHasher::verify(std::string_view input, const PasswordHash& hash) const {
    if (input.empty() || input.size() > crypto_pwhash_PASSWD_MAX || !validEncoding(hash)) {
        return false;
    }
    errno = 0;
    if (crypto_pwhash_str_verify(hash.encoded.c_str(), input.data(), input.size()) == 0) {
        return true;
    }
    if (errno == ENOMEM) { return Failure{ErrorCode::internalError}; }
    return false;
}
Result<bool> PasswordHasher::verifyDummy(std::string_view input) const {
    return verify(input, dummy_);
}
}  // namespace library::auth
