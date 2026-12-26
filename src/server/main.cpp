#include "health/health_handler.hpp"
#include "health/health_service.hpp"
#include "infra/config.hpp"
#include "infra/odbc_health_store.hpp"
#include <httplib.h>
#include <filesystem>
#include <iostream>
#include <string_view>

int wmain(int argc, wchar_t* argv[]) {
    auto configPath = std::filesystem::absolute(argv[0]).parent_path() / L"server.example.json";
    bool probeOnly = false;
    for (int index = 1; index < argc; ++index) {
        const std::wstring_view arg(argv[index]);
        if (arg == L"--config" && index + 1 < argc) {
            configPath = argv[++index];
        } else if (arg == L"--probe") {
            probeOnly = true;
        } else {
            std::cerr << "Usage: LibraryServer [--config FILE] [--probe]\n";
            return 2;
        }
    }

    try {
        const auto config = library::loadConfig(configPath);
        const library::OdbcHealthStore store(config.database);
        const library::HealthService service(store);
        if (probeOnly) {
            if (service.check() != library::HealthStatus::ready) {
                std::cerr << "Database check failed.\n";
                return 3;
            }
            std::wcout << L"ODBC OK: DB_NAME() matched " << config.database.name
                       << L", SELECT 1 = 1\n";
            return 0;
        }

        const library::HealthHandler handler(service);
        httplib::Server server;
        handler.registerRoutes(server);
        server.set_read_timeout(5);
        server.set_write_timeout(5);
        server.set_payload_max_length(16384);
        server.new_task_queue = [] { return new httplib::ThreadPool(4, 4, 32); };
        server.set_logger([](const httplib::Request& request, const httplib::Response& response) {
            if (request.method == "GET" && request.path == "/api/health") {
                const bool qt = request.get_header_value("User-Agent") == "LibraryClient/0.1";
                // 仅用于联调诊断，客户端标记不能作为身份凭据。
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
    } catch (const std::exception& error) {
        std::cerr << "Startup failed: " << error.what() << '\n';
        return 2;
    }
}
