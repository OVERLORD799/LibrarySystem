#include "books/book_handler.hpp"
#include "books/sql_book_store.hpp"
#include "readers/reader_handler.hpp"
#include "readers/sql_reader_store.hpp"
#include "loans/loan_handler.hpp"
#include "loans/sql_loan_store.hpp"
#include "auth/auth_handler.hpp"
#include "auth/contracts.hpp"
#include "auth/password_hasher.hpp"
#include "auth/sql_auth_store.hpp"
#include "health/health_handler.hpp"
#include "health/health_service.hpp"
#include "infra/config.hpp"
#include "infra/http.hpp"
#include "infra/local_input.hpp"
#include "infra/odbc_health_store.hpp"
#include <httplib.h>
#include <filesystem>
#include <iostream>
#include <string_view>

namespace {
using namespace library;
enum class Mode { serve, checkedServe, probe, admin, reader };

int activate(auth::AuthService& service, Mode mode, const std::string& name) {
    auth::Credentials input;
    input.loginName = name;
    if (!readLocalPassword(input.password)) {
        std::cerr << "A nonempty private password is required.\n";
        return 2;
    }
    const auto result = mode == Mode::admin ? service.initializePreset(input)
                                           : service.initializeSample(input);
    if (const auto* error = std::get_if<Failure>(&result)) {
        if (error->code == ErrorCode::commitUnknown) {
            std::cerr << "Commit outcome unknown. Check the account before retrying.\n";
            return 7;
        }
        std::cerr << "Local initialization rejected or database unavailable.\n";
        return 6;
    }
    if (!std::get<bool>(result)) {
        std::cerr << "Account already initialized. No changes made.\n";
        return 5;
    }
    std::cout << "Local initialization committed.\n";
    return 0;
}

int run(int argc, wchar_t* argv[]) {
    auto configPath = std::filesystem::absolute(argv[0]).parent_path() / L"server.example.json";
    Mode mode = Mode::serve;
    std::string login;
    for (int index = 1; index < argc; ++index) {
        const std::wstring_view arg(argv[index]);
        if (arg == L"--config" && index + 1 < argc) {
            configPath = argv[++index];
        } else if (arg == L"--require-schema" && mode == Mode::serve) {
            mode = Mode::checkedServe;
        } else if (arg == L"--probe" && mode == Mode::serve) {
            mode = Mode::probe;
        } else if (arg == L"--initialize-admin" && mode == Mode::serve) {
            mode = Mode::admin;
            login = "demo.admin";
        } else if (arg == L"--initialize-reader" && mode == Mode::serve && index + 1 < argc) {
            mode = Mode::reader;
            login = std::filesystem::path(argv[++index]).u8string();
        } else {
            std::cerr << "Usage: LibraryServer [--config FILE] [--require-schema | --probe | --initialize-admin | "
                         "--initialize-reader NAME]\n";
            return 2;
        }
    }

    const auto config = loadConfig(configPath);
    const OdbcHealthStore healthStore(config.database);
    const HealthService health(healthStore);
    if (mode == Mode::checkedServe && !healthStore.supportsBusiness()) {
        std::cerr << "Cannot access a compatible application database.\n";
        return 3;
    }
    if (mode == Mode::probe) {
        if (health.check() != HealthStatus::ready) {
            std::cerr << "Database check failed.\n";
            return 3;
        }
        std::wcout << L"ODBC OK: DB_NAME() matched " << config.database.name
                   << L", SELECT 1 = 1\n";
        return 0;
    }

    auth::SqlAuthStore store(config.database);
    const auth::PasswordHasher passwords;
    auth::SessionRegistry sessions;
    auth::AuthService service(store, sessions, passwords);
    if (mode == Mode::admin || mode == Mode::reader) { return activate(service, mode, login); }

    const HealthHandler healthHandler(health, service);
    const auth::AuthHandler authHandler(service);
    books::SqlBookStore bookStore(config.database);
    books::BookService bookService(bookStore);
    const books::BookHandler bookHandler(bookService, service);
    readers::SqlReaderStore readerStore(config.database);
    readers::ReaderService readerService(readerStore, service);
    const readers::ReaderHandler readerHandler(readerService, service);
    loans::SqlLoanStore loanStore(config.database);
    loans::LoanService loanService(loanStore);
    const loans::LoanHandler loanHandler(loanService, service);
    httplib::Server server;
    http::configure(server);
    healthHandler.registerRoutes(server);
    authHandler.registerRoutes(server);
    bookHandler.registerRoutes(server);
    readerHandler.registerRoutes(server);
    loanHandler.registerRoutes(server);
    server.set_logger([](const httplib::Request& request, const httplib::Response& response) {
        if (request.method == "GET" && request.path == "/api/health") {
            const bool qt = request.get_header_value("User-Agent") == "LibraryClient/0.4";
            std::cout << (qt ? "Qt" : "HTTP") << " GET /api/health " << response.status << std::endl;
        }
    });
    server.set_start_handler([port = config.port] {
        std::cout << "Listening on http://127.0.0.1:" << port << "/api/health" << std::endl;
    });
    if (!server.listen("127.0.0.1", config.port)) {
        std::cerr << "Cannot start loopback HTTP server.\n";
        return 4;
    }
    return 0;
}
}  // namespace

int wmain(int argc, wchar_t* argv[]) {
    try {
        return run(argc, argv);
    } catch (...) {
        std::cerr << "Startup failed. Check configuration, runtime and local resources.\n";
        return 2;
    }
}
