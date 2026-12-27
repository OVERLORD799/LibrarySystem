#include "infra/odbc_health_store.hpp"
#include "infra/odbc.hpp"
#include <filesystem>

namespace library {
bool OdbcHealthStore::ping() const {
    try {
        odbc::Connection connection(config_);
        odbc::Statement query(connection);
        query.execute(L"SELECT DB_NAME(), CAST(1 AS int)");
        if (!query.next()) { return false; }
        const auto database = query.text(1);
        return database && query.number(2) == 1 &&
            _wcsicmp(std::filesystem::u8path(*database).c_str(), config_.name.c_str()) == 0;
    } catch (const odbc::Failure&) {
        return false;
    }
}
}  // namespace library
