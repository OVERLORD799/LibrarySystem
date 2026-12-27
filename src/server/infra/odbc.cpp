#include "infra/odbc.hpp"
#include <array>
#include <cstdint>
#include <cstdio>

namespace library::odbc {
namespace {
SQLPOINTER attribute(std::uintptr_t value) {
    return reinterpret_cast<SQLPOINTER>(value);
}
std::wstring toWide(const std::string& value) {
    if (value.empty() || value.size() > INT_MAX) { throw Failure{}; }
    const auto count = static_cast<int>(value.size());
    const int units = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(), count, nullptr, 0);
    std::wstring converted(units, L'\0');
    if (!units || MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, value.data(), count,
                                     converted.data(), units) != units) { throw Failure{}; }
    return converted;
}
std::string toUtf8(const wchar_t* text, int units) {
    if (!units) { return {}; }
    const int n = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text, units,
                                      nullptr, 0, nullptr, nullptr);
    std::string converted(n, '\0');
    if (!n || WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, text, units,
                                  converted.data(), n, nullptr, nullptr) != n) { throw Failure{}; }
    return converted;
}
}  // namespace

Handle::Handle(SQLSMALLINT kind, SQLHANDLE parent) : kind_(kind) {
    if (!SQL_SUCCEEDED(SQLAllocHandle(kind, parent, &handle_))) { throw Failure{}; }
    if (kind == SQL_HANDLE_ENV) {
        try {
            check(SQLSetEnvAttr(handle_, SQL_ATTR_ODBC_VERSION, attribute(SQL_OV_ODBC3), 0));
        } catch (...) {
            SQLFreeHandle(kind_, handle_);
            throw;
        }
    }
}
Handle::~Handle() { SQLFreeHandle(kind_, handle_); }

void Handle::check(SQLRETURN status) const {
    if (SQL_SUCCEEDED(status)) { return; }
    // 诊断原文可能包含 SQL、参数或连接串。日志只保留状态码和数据库错误号。
    SQLWCHAR state[6]{};
    SQLINTEGER native{};
    for (SQLSMALLINT i = 1; i <= 8; ++i) {
        if (!SQL_SUCCEEDED(SQLGetDiagRecW(kind_, handle_, i, state, &native, nullptr, 0, nullptr))) {
            break;
        }
        std::fwprintf(stderr, L"ODBC SQLSTATE=%ls native=%ld\n", state, native);
    }
    throw Failure{};
}

Connection::Connection(const DatabaseConfig& config) : timeout_(config.timeoutSeconds) {
    connection_.check(SQLSetConnectAttrW(connection_.get(), SQL_ATTR_LOGIN_TIMEOUT,
                                          attribute(timeout_), 0));
    auto settings = L"Driver={" + config.driver + L"};Server=" + config.server + L";Database="
        + config.name + L";APP=LibrarySystem.Server;Trusted_Connection=Yes;Encrypt=Yes;TrustServerCertificate="
        + (config.trustServerCertificate ? L"Yes;" : L"No;");
    connection_.check(SQLDriverConnectW(connection_.get(), nullptr, settings.data(), SQL_NTS,
                                         nullptr, 0, nullptr, SQL_DRIVER_NOPROMPT));
}
Connection::~Connection() { SQLDisconnect(connection_.get()); }

Transaction::Transaction(Connection& db) : connection_(db.connection_) {
    connection_.check(SQLSetConnectAttrW(connection_.get(), SQL_ATTR_TXN_ISOLATION,
                                          attribute(SQL_TXN_READ_COMMITTED), 0));
    connection_.check(SQLSetConnectAttrW(connection_.get(), SQL_ATTR_AUTOCOMMIT,
                                          attribute(SQL_AUTOCOMMIT_OFF), 0));
}
Transaction::~Transaction() {
    if (active_) { SQLEndTran(SQL_HANDLE_DBC, connection_.get(), SQL_ROLLBACK); }
}
void Transaction::commit() {
    try {
        connection_.check(SQLEndTran(SQL_HANDLE_DBC, connection_.get(), SQL_COMMIT));
        active_ = false;
    } catch (const Failure&) {
        // 连接丢失时回滚只能尽力而为，不能推断服务器是否已经提交。
        throw CommitUnknown{};
    }
}

Statement::Parameter::~Parameter() {
    if (!ascii.empty()) { SecureZeroMemory(ascii.data(), ascii.size()); }
}
Statement::Statement(Connection& db) : statement_(SQL_HANDLE_STMT, db.connection_.get()) {
    statement_.check(SQLSetStmtAttrW(statement_.get(), SQL_ATTR_QUERY_TIMEOUT,
                                     attribute(db.timeout_), 0));
}
void Statement::bindInt(SQLINTEGER value) {
    auto& p = parameters_.emplace_back();
    p.integer = value;
    statement_.check(SQLBindParameter(statement_.get(), static_cast<SQLUSMALLINT>(parameters_.size()),
        SQL_PARAM_INPUT, SQL_C_SLONG, SQL_INTEGER, 10, 0, &p.integer, sizeof(p.integer), &p.size));
}
void Statement::bindText(const std::string& utf8, SQLULEN maxUnits) {
    auto& p = parameters_.emplace_back();
    p.wide = toWide(utf8);
    if (p.wide.size() > maxUnits) { throw Failure{}; }
    p.size = static_cast<SQLLEN>(p.wide.size() * sizeof(wchar_t));
    statement_.check(SQLBindParameter(statement_.get(), static_cast<SQLUSMALLINT>(parameters_.size()),
        SQL_PARAM_INPUT, SQL_C_WCHAR, SQL_WVARCHAR, maxUnits, 0, p.wide.data(), p.size, &p.size));
}
void Statement::bindAscii(const std::string& ascii, SQLULEN maxBytes) {
    if (ascii.empty() || ascii.size() > maxBytes || ascii.find('\0') != std::string::npos) {
        throw Failure{};
    }
    auto& p = parameters_.emplace_back();
    p.ascii = ascii;
    p.size = static_cast<SQLLEN>(p.ascii.size());
    statement_.check(SQLBindParameter(statement_.get(), static_cast<SQLUSMALLINT>(parameters_.size()),
        SQL_PARAM_INPUT, SQL_C_CHAR, SQL_VARCHAR, maxBytes, 0, p.ascii.data(), p.size, &p.size));
}
void Statement::execute(const wchar_t* sql) {
    const auto status = SQLExecDirectW(statement_.get(), const_cast<wchar_t*>(sql), SQL_NTS);
    if (status != SQL_NO_DATA) { statement_.check(status); }
}
bool Statement::next() {
    const auto status = SQLFetch(statement_.get());
    if (status == SQL_NO_DATA) { return false; }
    statement_.check(status);
    return true;
}
std::optional<int> Statement::number(SQLUSMALLINT column) {
    SQLINTEGER value{};
    SQLLEN size{};
    statement_.check(SQLGetData(statement_.get(), column, SQL_C_SLONG, &value, sizeof(value), &size));
    if (size == SQL_NULL_DATA) { return std::nullopt; }
    return static_cast<int>(value);
}
std::optional<std::string> Statement::text(SQLUSMALLINT column) {
    std::array<wchar_t, 257> buffer{};
    SQLLEN bytes{};
    statement_.check(SQLGetData(statement_.get(), column, SQL_C_WCHAR,
                                 buffer.data(), sizeof(buffer), &bytes));
    if (bytes == SQL_NULL_DATA) { return std::nullopt; }
    if (bytes < 0 || bytes % 2 != 0 || bytes >= static_cast<SQLLEN>(sizeof(buffer))) {
        throw Failure{};  // 不使用被截断的身份或凭据。
    }
    auto result = toUtf8(buffer.data(), static_cast<int>(bytes / 2));
    SecureZeroMemory(buffer.data(), sizeof(buffer));
    return result;
}
SQLLEN Statement::affected() {
    SQLLEN count{};
    statement_.check(SQLRowCount(statement_.get(), &count));
    return count;
}
}  // namespace library::odbc
