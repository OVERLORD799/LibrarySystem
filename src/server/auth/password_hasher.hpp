#pragma once
#include "auth/contracts.hpp"
#include <string_view>

namespace library::auth {
void ensureSodium();
class PasswordHasher {
public:
    PasswordHasher();
    Result<PasswordHash> hash(std::string_view input) const;
    bool validEncoding(const PasswordHash&) const;
    Result<bool> verify(std::string_view input, const PasswordHash&) const;
    Result<bool> verifyDummy(std::string_view input) const;
private:
    PasswordHash dummy_;
};
}  // namespace library::auth
