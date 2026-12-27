#pragma once

#include <chrono>
#include <cstdint>
#include <optional>
#include <string>
#include <variant>
#include <vector>

namespace library {
using Id = std::int32_t;
using Instant = std::chrono::time_point<std::chrono::system_clock, std::chrono::milliseconds>;
enum class Role { admin, reader };

struct Principal {
    Id accountId;
    Role role;
    std::optional<Id> readerId;  // 只从有效会话建立，管理员必须为空。
    std::string accountVersion{};  // 写事务等锁后复核，不接受或序列化此内部字段。
};
enum class ErrorCode {
    invalidArgument, unauthenticated, forbidden, notFound, duplicate, inUse,
    readerInactive, noAvailableCopy, loanNotActive, cancellationWindowExpired,
    duplicateLoginName, borrowLimitReached, invalidBatch, batchSizeExceeded, payloadTooLarge,
    unsupportedMediaType, internalError, databaseUnavailable, commitUnknown,
    // 仅在业务层区分原因，对外均映射为同一 UNAUTHENTICATED。
    badCredentials, accountDisabled
};
struct BatchIssue {
    int recordNumber;  // 请求中从 1 起的逻辑记录序号，不计算表头。
    std::optional<int> sourceLine;  // CSV 原始起始行，来源元数据非法时为空。
    std::string field, reason;
};
struct Failure {
    ErrorCode code;
    std::vector<BatchIssue> issues{};
};
using Done = std::monostate;
template<class T> using Result = std::variant<T, Failure>;

struct PageRequest { int page = 1; int pageSize = 20; };
struct ListQuery { PageRequest paging; std::optional<std::string> keyword; };
template<class T> struct Page {
    PageRequest paging;
    std::int32_t total;
    std::vector<T> items;
};

struct Category { Id categoryId; std::string categoryName; };
}  // namespace library
