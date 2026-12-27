#pragma once
#include "infra/config.hpp"
#include "library/domain.hpp"
#include <windows.h>
#include <sqlext.h>
#include <deque>
#include <optional>

namespace library::odbc {
enum class Kind { unique, reference, unavailable, timeout, deadlock, internal };
enum class Operation { handle, connect, statement, commit };
struct Diagnostic { std::string sqlState; long native; };
struct Failure {
    Operation operation = Operation::statement;
    std::vector<Diagnostic> diagnostics{};
    Kind kind() const noexcept;
};
// 使用方需明确真正可能的冲突。547 也可能是 CHECK，不能一律当成外键。
library::Failure mapFailure(const Failure&, ErrorCode unique = ErrorCode::internalError,
                           ErrorCode reference = ErrorCode::internalError);
struct CommitUnknown { Failure cause; };

// 每个请求独占连接树。子资源先于父资源析构，不允许复制句柄。
class Handle {
public:
    Handle(SQLSMALLINT kind, SQLHANDLE parent);
    ~Handle();
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    SQLHANDLE get() const { return handle_; }
    void check(SQLRETURN status, Operation op = Operation::statement) const;
private:
    SQLSMALLINT kind_;
    SQLHANDLE handle_ = SQL_NULL_HANDLE;
};

class Connection {
public:
    explicit Connection(const DatabaseConfig&);
    ~Connection();
private:
    friend class Statement;
    friend class Transaction;
    Handle environment_{SQL_HANDLE_ENV, SQL_NULL_HANDLE};
    Handle connection_{SQL_HANDLE_DBC, environment_.get()};
    int timeout_;
};

// 写操作独占本连接直至作用域结束。提交结果不明时抛出独立异常，禁止自动重试。
class Transaction {
public:
    explicit Transaction(Connection&);
    ~Transaction();
    Transaction(const Transaction&) = delete;
    Transaction& operator=(const Transaction&) = delete;
    void commit();
    void rollback() noexcept;
private:
    Handle& connection_;
    bool active_ = true;
};

class Statement {
public:
    explicit Statement(Connection&);
    void bindInt(SQLINTEGER value);
    void bindBigInt(std::int64_t value);
    void bindInstant(Instant value);
    void bindOptionalText(const std::optional<std::string>& utf8, SQLULEN maxUnits);
    void bindOptionalAscii(const std::optional<std::string>& ascii, SQLULEN maxBytes);
    void bindText(const std::string& utf8, SQLULEN maxUnits);
    void bindAscii(const std::string& ascii, SQLULEN maxBytes);
    void execute(const wchar_t* sql);
    bool next();
    bool moreResults();
    void finish();
    std::optional<Instant> instant(SQLUSMALLINT column);
    std::optional<int> number(SQLUSMALLINT column);
    std::optional<std::string> text(SQLUSMALLINT column);
    SQLLEN affected();
private:
    // SQLBindParameter 借用地址直到执行完毕，追加参数不能让旧地址失效。
    struct Parameter {
        SQLINTEGER integer{};
        SQLBIGINT bigInteger{};
        SQL_TIMESTAMP_STRUCT timestamp{};
        std::wstring wide;
        std::string ascii;
        SQLLEN size{};
        ~Parameter();
    };
    std::deque<Parameter> parameters_;
    Handle statement_;
};
}  // namespace library::odbc
