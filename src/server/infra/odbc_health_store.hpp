#pragma once
#include "health/health_service.hpp"
#include "infra/config.hpp"

namespace library {
class OdbcHealthStore final : public IHealthStore {
public:
    explicit OdbcHealthStore(const DatabaseConfig& config) : config_(config) {}
    bool ping() const override;
    bool supportsBusiness() const;
private:
    DatabaseConfig config_;
};
}  // namespace library
