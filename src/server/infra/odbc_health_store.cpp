#include "infra/odbc_health_store.hpp"
#include <windows.h>
#include <sqlext.h>
#include <array>
#include <cstdint>
#include <cstdio>
#include <stdexcept>

namespace library {
namespace {
// ODBC 诊断只输出 SQLSTATE 和原生错误号，不写入连接串或服务器返回的文本。
struct OdbcFailure {};

void requireSuccess(SQLRETURN result, SQLSMALLINT type, SQLHANDLE handle) {
    if (SQL_SUCCEEDED(result)) { return; }
    SQLWCHAR state[6]{};
    SQLWCHAR message[256]{};
    SQLINTEGER nativeCode{};
    if (handle && SQL_SUCCEEDED(SQLGetDiagRecW(type, handle, 1, state, &nativeCode,
                                              message, 256, nullptr))) {
        std::fwprintf(stderr, L"ODBC SQLSTATE=%ls native=%ld\n", state, nativeCode);
    }
    throw OdbcFailure{};
}

class Handle {
public:
    Handle(SQLSMALLINT kind, SQLHANDLE parent) : type_(kind) {
        if (!SQL_SUCCEEDED(SQLAllocHandle(kind, parent, &handle_))) { throw OdbcFailure{}; }
    }
    ~Handle() {
        if (connected_) { SQLDisconnect(handle_); }
        SQLFreeHandle(type_, handle_);
    }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    SQLHANDLE get() const { return handle_; }
    void check(SQLRETURN result) const { requireSuccess(result, type_, handle_); }
    void connect(std::wstring connectionString) {
        check(SQLDriverConnectW(handle_, nullptr, connectionString.data(), SQL_NTS,
                                nullptr, 0, nullptr, SQL_DRIVER_NOPROMPT));
        connected_ = true;
    }
private:
    SQLSMALLINT type_;
    SQLHANDLE handle_ = SQL_NULL_HANDLE;
    bool connected_ = false;
};
}  // namespace

bool OdbcHealthStore::ping() const {
    try {
        Handle environment(SQL_HANDLE_ENV, SQL_NULL_HANDLE);
        environment.check(SQLSetEnvAttr(environment.get(), SQL_ATTR_ODBC_VERSION,
                                        reinterpret_cast<SQLPOINTER>(SQL_OV_ODBC3), 0));
        Handle connection(SQL_HANDLE_DBC, environment.get());
        const auto timeout = reinterpret_cast<SQLPOINTER>(
            static_cast<std::uintptr_t>(config_.timeoutSeconds));
        connection.check(SQLSetConnectAttrW(connection.get(), SQL_ATTR_LOGIN_TIMEOUT, timeout, 0));
        connection.connect(L"Driver={" + config_.driver + L"};Server=" + config_.server
            + L";Database=" + config_.name + L";Trusted_Connection=Yes;Encrypt=Yes;"
              L"TrustServerCertificate=" + (config_.trustServerCertificate ? L"Yes;" : L"No;"));

        Handle statement(SQL_HANDLE_STMT, connection.get());
        statement.check(SQLSetStmtAttrW(statement.get(), SQL_ATTR_QUERY_TIMEOUT, timeout, 0));
        SQLWCHAR sql[] = L"SELECT DB_NAME(), CAST(1 AS int)";
        statement.check(SQLExecDirectW(statement.get(), sql, SQL_NTS));
        statement.check(SQLFetch(statement.get()));
        std::array<SQLWCHAR, 129> database{};
        SQLINTEGER value{};
        SQLLEN nameLength{}, numberLength{};
        statement.check(SQLGetData(statement.get(), 1, SQL_C_WCHAR, database.data(),
                                    sizeof(database), &nameLength));
        statement.check(SQLGetData(statement.get(), 2, SQL_C_SLONG, &value,
                                    sizeof(value), &numberLength));
        return nameLength > 0 && numberLength != SQL_NULL_DATA && value == 1
               && _wcsicmp(database.data(), config_.name.c_str()) == 0;
    } catch (const OdbcFailure&) {
        return false;
    }
}
}  // namespace library
