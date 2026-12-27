// 独立测试进程。真实 Handler、Service、SQL 事务，借阅时钟只接受父进程管道输入。
// 认证仍使用真实 UTC。正式服务端不链接此文件，配置与 HTTP 都没有调时入口。
#include "auth/auth_handler.hpp"
#include "auth/password_hasher.hpp"
#include "auth/sql_auth_store.hpp"
#include "health/health_handler.hpp"
#include "infra/http.hpp"
#include "infra/odbc.hpp"
#include "infra/odbc_health_store.hpp"
#include "loans/loan_handler.hpp"
#include "loans/sql_loan_store.hpp"
#include <httplib.h>
#include <atomic>
#include <iostream>
#include <thread>

using namespace library;
namespace {
bool recognized(const DatabaseConfig& config) {
    if (config.name != L"LibrarySystem_Test_Loans" || config.server != L".\\SQLEXPRESS") { return false; }
    odbc::Connection connection(config);
    odbc::Statement query(connection);
    query.execute(LR"(SELECT 1 WHERE DB_NAME()=N'LibrarySystem_Test_Loans'
        AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
            AND name=N'LibrarySystemSchema' AND CONVERT(nvarchar(32),value)=N'round2b')
        AND EXISTS (SELECT 1 FROM sys.extended_properties WHERE class=0
            AND name=N'LibrarySystemFixture' AND CONVERT(nvarchar(32),value)=N'business-loans'))");
    return query.next() && query.number(1) == 1;
}
}  // namespace

int wmain(int argc, wchar_t** argv) {
    if (argc != 3 || std::wstring_view(argv[1]) != L"--config") { return 2; }
    const auto config = loadConfig(argv[2]);
    if (!recognized(config.database)) { return 2; }

    auth::SqlAuthStore accounts(config.database);
    const auth::PasswordHasher hasher;
    auth::SessionRegistry sessions;
    auth::AuthService authService(accounts, sessions, hasher);
    const OdbcHealthStore healthStore(config.database);
    const HealthService health(healthStore);
    std::atomic<std::int64_t> milliseconds{auth::utcNow().time_since_epoch().count()};
    loans::SqlLoanStore store(config.database, [&] {
        return Instant{std::chrono::milliseconds{milliseconds.load()}};
    });
    loans::LoanService service(store);
    const auth::AuthHandler authHandler(authService);
    const HealthHandler healthHandler(health, authService);
    const loans::LoanHandler loanHandler(service, authService);
    httplib::Server server;
    http::configure(server);
    authHandler.registerRoutes(server);
    healthHandler.registerRoutes(server);
    loanHandler.registerRoutes(server);
    if (!server.bind_to_port("127.0.0.1", config.port)) { return 3; }
    std::thread worker([&] { server.listen_after_bind(); });
    std::int64_t value{};
    while (std::cin >> value && value > 0 && value <= 4102444800000LL) {
        milliseconds = value;
        std::cout << "Loan UTC ms " << value << std::endl;
    }
    server.stop();
    worker.join();
}
