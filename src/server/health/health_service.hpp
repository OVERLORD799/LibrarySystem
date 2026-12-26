#pragma once

namespace library {
class IHealthStore {
public:
    virtual ~IHealthStore() = default;
    virtual bool ping() const = 0;
};

enum class HealthStatus { ready, databaseUnavailable };

class HealthService {
public:
    explicit HealthService(const IHealthStore& store) : store_(store) {}
    HealthStatus check() const;
private:
    const IHealthStore& store_;
};
}  // namespace library
