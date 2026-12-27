// 集成测试专用进程。使用正式 Handler、Service、ODBC 和集成库，时钟控制仅走父进程管道。
// 与 LibraryServer 分开编译，发行程序没有调时和故障注入入口。
#include "auth/auth_handler.hpp"
#include "auth/password_hasher.hpp"
#include "auth/sql_auth_store.hpp"
#include "health/health_handler.hpp"
#include "infra/http.hpp"
#include "infra/odbc_health_store.hpp"
#include <httplib.h>
#include <atomic>
#include <iostream>
#include <thread>

using namespace library;
using namespace std::chrono_literals;
namespace {
enum Mode { normal, almost, exact, expired, shortClient, slowLogin, slowLogout, fault };

class ControlledStore final : public auth::IAuthStore {
public:
    ControlledStore(const DatabaseConfig& config, const std::atomic<Mode>& mode) : sql_(config), mode_(mode) {}
    Result<auth::AccountRecord> findByLogin(const std::string& login) override {
        if (mode_ == fault) { throw std::runtime_error("Injected failure"); }
        return sql_.findByLogin(login);
    }
    Result<auth::AccountRecord> findById(Id id) override { return sql_.findById(id); }
    Result<bool> enablePresetIfUnset(Id, const auth::PasswordHash&) override {
        return Failure{ErrorCode::forbidden};
    }
    Result<bool> enableSampleIfUnset(Id, const auth::PasswordHash&) override {
        return Failure{ErrorCode::forbidden};
    }
private:
    auth::SqlAuthStore sql_;
    const std::atomic<Mode>& mode_;
};
}  // namespace

int wmain(int argc, wchar_t** argv) {
    if (argc != 3 || std::wstring_view(argv[1]) != L"--config") { return 2; }
    const auto config = loadConfig(argv[2]);
    if (config.database.name != L"LibrarySystem_Test_Integration" ||
        config.database.server != L".\\SQLEXPRESS") { return 2; }
    std::atomic<Mode> mode{normal};
    const auto start = auth::utcNow();
    const auto clock = [&] {
        switch (mode.load()) {
        case almost: return start + 2h - 1ms;
        case exact: return start + 2h;
        case expired: return start + 2h + 1ms;
        case shortClient: return auth::utcNow() - 2h + 4s;
        default: return start;
        }
    };
    ControlledStore store(config.database, mode);
    const auth::PasswordHasher hasher;
    auth::SessionRegistry sessions;
    auth::AuthService authService(store, sessions, hasher, clock);
    const OdbcHealthStore healthStore(config.database);
    const HealthService health(healthStore);
    const auth::AuthHandler authHandler(authService);
    const HealthHandler healthHandler(health, authService);
    httplib::Server server;
    http::configure(server);
    authHandler.registerRoutes(server);
    healthHandler.registerRoutes(server);
    server.set_post_routing_handler([&](const httplib::Request& request, httplib::Response& response) {
        if (request.path == "/api/auth/logout" && response.status == 200) {
            const auto state = sessions.lookup(http::bearer(request), clock());
            const auto* error = std::get_if<Failure>(&state);
            if (error && error->code == ErrorCode::unauthenticated) {
                std::cout << "Observed logout and revoked session" << std::endl;
            }
        }
        if (mode == slowLogin && request.path == "/api/auth/login") { std::this_thread::sleep_for(10s); }
        if (mode == slowLogout && request.path == "/api/auth/logout") { std::this_thread::sleep_for(2400ms); }
    });
    if (!server.bind_to_port("127.0.0.1", config.port)) { return 3; }
    std::thread worker([&] { server.listen_after_bind(); });
    int selected{};
    while (std::cin >> selected && selected >= normal && selected <= fault) {
        mode = static_cast<Mode>(selected);
        std::cout << "Clock mode " << selected << std::endl;
    }
    server.stop();
    worker.join();
}
