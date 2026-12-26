#include "health/health_service.hpp"

namespace {
struct FakeHealthStore final : library::IHealthStore {
    bool online = false;
    mutable int calls = 0;
    bool ping() const override { ++calls; return online; }
};
}

int main() {
    FakeHealthStore store;
    const library::HealthService service(store);
    if (service.check() != library::HealthStatus::databaseUnavailable) { return 1; }
    store.online = true;
    if (service.check() != library::HealthStatus::ready) { return 2; }
    if (store.calls != 2) { return 3; }
    return 0;
}
