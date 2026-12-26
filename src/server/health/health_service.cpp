#include "health/health_service.hpp"

namespace library {
HealthStatus HealthService::check() const {
    return store_.ping() ? HealthStatus::ready : HealthStatus::databaseUnavailable;
}
}  // namespace library
