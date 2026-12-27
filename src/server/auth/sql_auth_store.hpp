#pragma once
#include "auth/contracts.hpp"
#include "infra/config.hpp"

namespace library::auth {
class SqlAuthStore final : public IAuthStore {
public:
    explicit SqlAuthStore(const DatabaseConfig& config) : config_(config) {}
    Result<AccountRecord> findByLogin(const std::string& loginName) override;
    Result<AccountRecord> findById(Id accountId) override;
    Result<bool> enablePresetIfUnset(Id accountId, const PasswordHash&) override;
    Result<bool> enableSampleIfUnset(Id accountId, const PasswordHash&) override;
private:
    Result<AccountRecord> find(const std::string* loginName, Id accountId);
    Result<bool> enable(Id accountId, const PasswordHash&, Role expectedRole);
    DatabaseConfig config_;
};
}  // namespace library::auth
